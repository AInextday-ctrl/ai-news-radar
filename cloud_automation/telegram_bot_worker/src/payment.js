/**
 * Zero-private-key USDT (TRC20) & Base (USDC / USDT) on-chain payment engine.
 * Uses unique 4-decimal penny matching (e.g. 16.9042 USDT) within a 30-minute window,
 * plus automatic manual TxHash verification fallback.
 */

import { ERC20_TRANSFER_TOPIC, TOKEN_CONTRACTS, getPricingPlans, getWorkerTrackMode, normalizeProductLine } from "./config.js";
import { ensureDualTrackSchema, getFoundingSoldCount, incrementFoundingSoldCount } from "./db.js";
import { t } from "./i18n.js";
import { createSingleUseInviteLink, sendMessage } from "./telegram.js";

export function toMicroUnits(amountStr) {
  const num = typeof amountStr === "number" ? amountStr : parseFloat(String(amountStr || "0"));
  if (!Number.isFinite(num) || num <= 0) return 0n;
  return BigInt(Math.round(num * 1_000_000));
}

export function getWalletAddress(env, network) {
  if (network === "trc20") return String(env.WALLET_TRC20_ADDRESS || "").trim();
  if (network === "base_usdc" || network === "base_usdt") {
    return String(env.WALLET_BASE_ADDRESS || "").trim();
  }
  return "";
}

function padEvmAddressTopic(address) {
  const clean = String(address || "").toLowerCase().replace(/^0x/, "");
  return `0x${clean.padStart(64, "0")}`;
}

export async function generateUniquePayAmount(env, network, basePrice) {
  const nowIso = new Date().toISOString();
  const activeRes = await env.DB.prepare(
    "SELECT pay_amount FROM orders WHERE network = ? AND status = 'pending' AND expires_at > ?"
  )
    .bind(network, nowIso)
    .all();

  const used = new Set((activeRes.results || []).map((r) => String(r.pay_amount)));
  const baseCents = Math.round(Number(basePrice) * 100) / 100;

  // Try random 4-decimal suffix .xx01 .. .xx99 (within +0.0001 to +0.0999)
  for (let attempt = 0; attempt < 80; attempt += 1) {
    const suffix = Math.floor(Math.random() * 989) + 11; // 11..999 => +0.0011..+0.0999
    const candidate = (baseCents + suffix / 10000).toFixed(4);
    if (!used.has(candidate)) {
      return candidate;
    }
  }
  // Deterministic fallback scan
  for (let s = 1; s < 9999; s += 1) {
    const candidate = (baseCents + s / 10000).toFixed(4);
    if (!used.has(candidate)) return candidate;
  }
  throw new Error("Unable to allocate unique payment amount");
}

export async function createVipOrder(env, userId, planCode, network, productLine = "ai") {
  await ensureDualTrackSchema(env);
  const tokenInfo = TOKEN_CONTRACTS[network];
  if (!tokenInfo) throw new Error(`Unsupported network: ${network}`);

  const payAddress = getWalletAddress(env, network);
  if (!payAddress) {
    return { error: "wallet_not_configured" };
  }

  const track = normalizeProductLine(productLine);
  const foundingSold = await getFoundingSoldCount(env);
  const { plans } = getPricingPlans(env, foundingSold, track);
  const plan = plans[planCode];
  if (!plan) throw new Error(`Unsupported plan: ${planCode}`);

  // Cancel user's older pending orders to keep UX clean
  await env.DB.prepare("UPDATE orders SET status = 'expired' WHERE user_id = ? AND status = 'pending'")
    .bind(userId)
    .run();

  const payAmount = await generateUniquePayAmount(env, network, plan.price);
  const now = new Date();
  const expires = new Date(now.getTime() + 30 * 60 * 1000);
  const orderId = `VIP${Date.now().toString(36).toUpperCase()}${Math.floor(Math.random() * 90 + 10)}`;
  const botTrack = getWorkerTrackMode(env);

  await env.DB.prepare(
    `INSERT INTO orders
     (order_id, user_id, plan_code, product_line, bot_track, days, network, base_amount, pay_amount, pay_address, status, created_at, expires_at)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)`
  )
    .bind(
      orderId,
      userId,
      plan.code,
      track,
      botTrack,
      plan.days,
      network,
      plan.price,
      payAmount,
      payAddress,
      now.toISOString(),
      expires.toISOString()
    )
    .run();

  return {
    orderId,
    productLine: track,
    plan,
    tokenInfo,
    payAmount,
    payAddress,
    expiresAt: expires.toISOString(),
  };
}

/**
 * Fetches recent confirmed TRC20 USDT transfers TO our cold wallet via TronGrid API.
 */
async function fetchRecentTrc20Transfers(env, walletAddress) {
  const baseUrl = (env.TRONGRID_BASE_URL || "https://api.trongrid.io").replace(/\/$/, "");
  const contract = TOKEN_CONTRACTS.trc20.contract;
  const minTs = Date.now() - 45 * 60 * 1000;
  const url =
    `${baseUrl}/v1/accounts/${encodeURIComponent(walletAddress)}/transactions/trc20` +
    `?only_to=true&only_confirmed=true&limit=50&min_timestamp=${minTs}&contract_address=${contract}`;

  const headers = { Accept: "application/json" };
  if (env.TRONGRID_API_KEY) {
    headers["TRON-PRO-API-KEY"] = env.TRONGRID_API_KEY;
  }

  const res = await fetch(url, { headers });
  if (!res.ok) {
    console.error(`[TRC20 Scanner] HTTP ${res.status}`);
    return [];
  }
  const data = await res.json();
  const rows = Array.isArray(data?.data) ? data.data : [];
  return rows.map((tx) => ({
    txHash: String(tx.transaction_id || ""),
    to: String(tx.to || ""),
    amountMicro: BigInt(tx.value || "0"),
    timestampMs: Number(tx.block_timestamp || 0),
    network: "trc20",
  }));
}

function getBaseRpcCandidates(env) {
  const configured = String(env.BASE_RPC_URL || "").trim();
  const list = [
    "https://base-rpc.publicnode.com",
    configured || "https://mainnet.base.org",
    "https://base.meowrpc.com",
  ].filter(Boolean);
  return [...new Set(list)];
}

async function baseRpcCall(env, method, params) {
  const rpcs = getBaseRpcCandidates(env);
  for (const rpcUrl of rpcs) {
    try {
      const res = await fetch(rpcUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
      });
      if (!res.ok) continue;
      const json = await res.json().catch(() => null);
      if (json && !json.error && json.result !== undefined) {
        return json.result;
      }
    } catch {
      // Fail over to next public Base RPC
    }
  }
  return null;
}

/**
 * Fetches recent ERC-20 Transfer logs TO our Base cold wallet via Base JSON-RPC `eth_getLogs`
 * with automatic multi-RPC failover (avoids publicnode/mainnet 429 rate limits).
 */
async function fetchRecentBaseTransfers(env, walletAddress, network) {
  const tokenInfo = TOKEN_CONTRACTS[network];
  if (!tokenInfo) return [];

  const latestHex = await baseRpcCall(env, "eth_blockNumber", []);
  const latestBlock = parseInt(latestHex || "0x0", 16);
  if (!latestBlock) return [];

  // Base produces ~1 block every 2 seconds => 1200 blocks ≈ 40 minutes
  const fromBlock = Math.max(0, latestBlock - 1200);
  const toTopic = padEvmAddressTopic(walletAddress);

  const logs = await baseRpcCall(env, "eth_getLogs", [
    {
      fromBlock: `0x${fromBlock.toString(16)}`,
      toBlock: `0x${latestBlock.toString(16)}`,
      address: tokenInfo.contract,
      topics: [ERC20_TRANSFER_TOPIC, null, toTopic],
    },
  ]);
  if (!Array.isArray(logs)) return [];

  return logs.map((log) => ({
    txHash: String(log.transactionHash || "").toLowerCase(),
    to: walletAddress.toLowerCase(),
    amountMicro: BigInt(log.data || "0x0"),
    // Approximate timestamp (all logs are within the last ~40 min window)
    timestampMs: Date.now() - (latestBlock - parseInt(log.blockNumber || "0x0", 16)) * 2000,
    network,
  }));
}

async function isTxAlreadyUsed(env, txHash) {
  const row = await env.DB.prepare("SELECT tx_hash FROM used_tx_hashes WHERE tx_hash = ?")
    .bind(txHash)
    .first();
  return Boolean(row);
}

/**
 * Atomically marks a paid order, records used_tx_hashes to prevent replay,
 * activates/extends VIP duration, and notifies the user with an optional private VIP group link.
 */
export async function finalizePaidOrder(env, order, txHash, verifiedAmountStr) {
  const now = new Date();
  const nowIso = now.toISOString();

  // Replay guard: insert unique txHash first
  try {
    await env.DB.prepare(
      "INSERT INTO used_tx_hashes (tx_hash, network, order_id, user_id, amount, created_at) VALUES (?, ?, ?, ?, ?, ?)"
    )
      .bind(txHash, order.network, order.order_id, order.user_id, verifiedAmountStr, nowIso)
      .run();
  } catch {
    // Already processed by a concurrent trigger
    return { alreadyProcessed: true };
  }

  const updateRes = await env.DB.prepare(
    "UPDATE orders SET status = 'paid', tx_hash = ?, paid_at = ? WHERE order_id = ? AND status = 'pending'"
  )
    .bind(txHash, nowIso, order.order_id)
    .run();

  if ((updateRes?.meta?.changes ?? 0) === 0) {
    return { alreadyProcessed: true };
  }

  // Extend VIP expiration from max(now, existing expiry) strictly per product_line
  const track = normalizeProductLine(order.product_line || "ai");
  const user = await env.DB.prepare("SELECT * FROM users WHERE user_id = ?")
    .bind(order.user_id)
    .first();

  const addMs = Number(order.days) * 86400 * 1000;
  const aiBaseMs = Math.max(Date.now(), user?.vip_until ? new Date(user.vip_until).getTime() : 0);
  const finBaseMs = Math.max(Date.now(), user?.fin_vip_until ? new Date(user.fin_vip_until).getTime() : 0);
  const newAiIso = track === "ai" || track === "bundle" ? new Date(aiBaseMs + addMs).toISOString() : user?.vip_until || null;
  const newFinIso = track === "finance" || track === "bundle" ? new Date(finBaseMs + addMs).toISOString() : user?.fin_vip_until || null;

  await env.DB.prepare(
    "UPDATE users SET vip_until = ?, fin_vip_until = ?, last_reminded_day = NULL, updated_at = ? WHERE user_id = ?"
  )
    .bind(newAiIso, newFinIso, nowIso, order.user_id)
    .run();

  await incrementFoundingSoldCount(env);

  const lang = user?.lang || "en";
  const buttons = [];
  const primaryUntilIso = track === "finance" ? newFinIso : newAiIso;

  // Optional Private VIP Group one-time approval invite link (AI Worker only unless Finance has its own VIP group)
  const workerTrack = getWorkerTrackMode(env);
  if (env.TG_VIP_CHAT_ID && (workerTrack === "finance" ? track === "finance" || track === "bundle" : track === "ai" || track === "bundle")) {
    const invite = await createSingleUseInviteLink(
      env,
      env.TG_VIP_CHAT_ID,
      `VIP_${order.user_id}_${order.order_id}`
    );
    if (invite?.ok && invite.result?.invite_link) {
      buttons.push([{ text: t(lang, "btnJoinVipGroup"), url: invite.result.invite_link }]);
    }
  }
  const navRow = [];
  if (track === "ai" || track === "bundle") {
    navRow.push({ text: t(lang, "btnToday"), callback_data: "today:ai" });
  }
  if (track === "finance" || track === "bundle") {
    navRow.push({ text: t(lang, "btnFinanceToday"), callback_data: "today:finance" });
  }
  if (navRow.length) buttons.push(navRow);

  const sisterBot = String(env.SISTER_BOT_USERNAME || "").replace(/^@/, "");
  if (track === "bundle" && sisterBot) {
    const isZh = lang === "zh-hans" || lang === "zh-hant";
    const sisterLabel =
      workerTrack === "finance"
        ? isZh
          ? "🤖 前往 AI 雷达机器人"
          : "🤖 Open AI Radar Bot"
        : isZh
          ? "💹 前往财经雷达机器人"
          : "💹 Open Finance Radar Bot";
    buttons.push([{ text: sisterLabel, url: `https://t.me/${sisterBot}?start=${workerTrack === "finance" ? "today" : "finance"}` }]);
  }

  const trackLabel = t(lang, track === "bundle" ? "trackBundleName" : track === "finance" ? "trackFinName" : "trackAiName");

  await sendMessage(
    env,
    order.user_id,
    t(lang, "orderPaidSuccess", {
      txHash,
      trackLabel,
      vipUntil: String(primaryUntilIso || nowIso).slice(0, 16).replace("T", " "),
    }),
    { reply_markup: { inline_keyboard: buttons } }
  );

  return { ok: true, productLine: track, vipUntil: newAiIso, finVipUntil: newFinIso };
}

/**
 * Scans all pending orders across TRC20 and Base and automatically confirms matches.
 */
export async function verifyPendingOrders(env) {
  await ensureDualTrackSchema(env);
  const nowIso = new Date().toISOString();

  // First expire stale orders (scoped by worker track when configured so dual bots don't collide)
  const hasTrackMode = Boolean(env?.TRACK_MODE);
  const botTrack = getWorkerTrackMode(env);
  if (hasTrackMode) {
    await env.DB.prepare("UPDATE orders SET status = 'expired' WHERE status = 'pending' AND expires_at <= ? AND COALESCE(bot_track, 'ai') = ?")
      .bind(nowIso, botTrack)
      .run();
  } else {
    await env.DB.prepare("UPDATE orders SET status = 'expired' WHERE status = 'pending' AND expires_at <= ?")
      .bind(nowIso)
      .run();
  }

  const pendingRes = hasTrackMode
    ? await env.DB.prepare(
        "SELECT * FROM orders WHERE status = 'pending' AND expires_at > ? AND COALESCE(bot_track, 'ai') = ? ORDER BY created_at ASC LIMIT 50"
      )
        .bind(nowIso, botTrack)
        .all()
    : await env.DB.prepare(
        "SELECT * FROM orders WHERE status = 'pending' AND expires_at > ? ORDER BY created_at ASC LIMIT 50"
      )
        .bind(nowIso)
        .all();

  const pending = pendingRes.results || [];
  if (!pending.length) return { checked: 0, paid: 0 };

  const networksNeeded = new Set(pending.map((o) => o.network));
  const transfersByNetwork = new Map();

  for (const net of networksNeeded) {
    const addr = getWalletAddress(env, net);
    if (!addr) continue;
    try {
      if (net === "trc20") {
        transfersByNetwork.set(net, await fetchRecentTrc20Transfers(env, addr));
      } else if (net === "base_usdc" || net === "base_usdt") {
        transfersByNetwork.set(net, await fetchRecentBaseTransfers(env, addr, net));
      }
    } catch (err) {
      console.error(`[Payment Scanner] Error scanning ${net}:`, err?.message || err);
    }
  }

  let paidCount = 0;
  for (const order of pending) {
    const txs = transfersByNetwork.get(order.network) || [];
    const expectedMicro = toMicroUnits(order.pay_amount);
    const createdMs = new Date(order.created_at).getTime() - 120_000; // 2 min clock skew tolerance

    for (const tx of txs) {
      if (tx.amountMicro !== expectedMicro) continue;
      if (tx.timestampMs && tx.timestampMs < createdMs) continue;
      if (await isTxAlreadyUsed(env, tx.txHash)) continue;

      const res = await finalizePaidOrder(env, order, tx.txHash, order.pay_amount);
      if (res?.ok) {
        paidCount += 1;
        break;
      }
    }
  }

  return { checked: pending.length, paid: paidCount };
}

/**
 * Fallback verification when a user pastes their raw TxHash (e.g. forgot the 4-decimal suffix).
 * Accepts any unused transfer to our cold wallet whose amount >= 98% of order.base_amount.
 */
export async function verifyManualTxHash(env, userId, rawTxHash) {
  const txHash = String(rawTxHash || "").trim();
  const isEvm = /^0x[0-9a-fA-F]{64}$/.test(txHash);
  const isTron = /^[0-9a-fA-F]{64}$/.test(txHash);
  if (!isEvm && !isTron) {
    return { ok: false, reason: "invalid_format" };
  }

  const normalizedHash = isEvm ? txHash.toLowerCase() : txHash;
  if (await isTxAlreadyUsed(env, normalizedHash)) {
    return { ok: false, reason: "already_used" };
  }

  // Look up user's most recent pending (or recently expired within 2h) order
  const since2h = new Date(Date.now() - 2 * 3600 * 1000).toISOString();
  const order = await env.DB.prepare(
    `SELECT * FROM orders
     WHERE user_id = ? AND status IN ('pending', 'expired') AND created_at >= ?
     ORDER BY created_at DESC LIMIT 1`
  )
    .bind(userId, since2h)
    .first();

  if (!order) {
    return { ok: false, reason: "no_recent_order" };
  }

  const minAcceptedMicro = BigInt(Math.floor(Number(order.base_amount) * 0.98 * 1_000_000));

  if (isEvm && (order.network === "base_usdc" || order.network === "base_usdt")) {
    const receipt = await baseRpcCall(env, "eth_getTransactionReceipt", [normalizedHash]);
    if (!receipt || receipt.status !== "0x1") return { ok: false, reason: "tx_not_confirmed" };

    const expectedToTopic = padEvmAddressTopic(order.pay_address);
    const allowedContracts = new Set([
      TOKEN_CONTRACTS.base_usdc.contract.toLowerCase(),
      TOKEN_CONTRACTS.base_usdt.contract.toLowerCase(),
    ]);

    for (const log of receipt.logs || []) {
      if (
        allowedContracts.has(String(log.address || "").toLowerCase()) &&
        log.topics?.[0]?.toLowerCase() === ERC20_TRANSFER_TOPIC &&
        log.topics?.[2]?.toLowerCase() === expectedToTopic
      ) {
        const amt = BigInt(log.data || "0x0");
        if (amt >= minAcceptedMicro) {
          // Ensure order is marked pending if it just expired, then finalize
          await env.DB.prepare("UPDATE orders SET status = 'pending' WHERE order_id = ?")
            .bind(order.order_id)
            .run();
          const finalRes = await finalizePaidOrder(
            env,
            { ...order, status: "pending" },
            normalizedHash,
            (Number(amt) / 1_000_000).toFixed(4)
          );
          return { ok: Boolean(finalRes?.ok), txHash: normalizedHash };
        }
      }
    }
    return { ok: false, reason: "no_matching_transfer" };
  }

  if (isTron && order.network === "trc20") {
    const txs = await fetchRecentTrc20Transfers(env, order.pay_address);
    const hit = txs.find(
      (tx) => tx.txHash.toLowerCase() === normalizedHash.toLowerCase() && tx.amountMicro >= minAcceptedMicro
    );
    if (hit) {
      await env.DB.prepare("UPDATE orders SET status = 'pending' WHERE order_id = ?")
        .bind(order.order_id)
        .run();
      const finalRes = await finalizePaidOrder(
        env,
        { ...order, status: "pending" },
        hit.txHash,
        (Number(hit.amountMicro) / 1_000_000).toFixed(4)
      );
      return { ok: Boolean(finalRes?.ok), txHash: hit.txHash };
    }
  }

  return { ok: false, reason: "not_found" };
}
