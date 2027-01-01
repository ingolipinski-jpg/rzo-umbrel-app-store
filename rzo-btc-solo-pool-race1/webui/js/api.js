"use strict";

const API_BASE = "/api";
const REFRESH_INTERVAL = 5000;
const HASH_HISTORY_RANGE = 30 * 60 * 1000;

let hashrateHistory = [];
let historyInterval = 30000;
let refreshInProgress = false;
let lastSuccessfulUpdate = 0;
let lastServerHistoryFetch = 0;

async function fetchJson(path) {
    const response = await fetch(`${API_BASE}${path}`, {
        cache: "no-store",
        headers: {
            Accept: "application/json"
        }
    });

    if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    return response.json();
}

function getElement(id) {
    return document.getElementById(id);
}

function setValue(id, value, animate = true) {
    const element = getElement(id);

    if (!element) {
        return;
    }

    const newValue = value ?? "-";

    if (element.textContent === String(newValue)) {
        return;
    }

    element.textContent = newValue;

    if (animate) {
        element.classList.remove("rzo-value-updated");

        void element.offsetWidth;

        element.classList.add("rzo-value-updated");
    }
}

function formatDifficulty(value) {
    const number = Number(value);

    if (!Number.isFinite(number)) {
        return "-";
    }

    const absolute = Math.abs(number);

    const units = [
        [1e18, "E"],
        [1e15, "P"],
        [1e12, "T"],
        [1e9, "G"],
        [1e6, "M"],
        [1e3, "K"]
    ];

    for (const [divisor, suffix] of units) {
        if (absolute >= divisor) {
            return `${(number / divisor).toLocaleString("de-DE", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            })} ${suffix}`;
        }
    }

    return number.toLocaleString("de-DE", {
        maximumFractionDigits: 2
    });
}

function formatHashrate(value) {
    const number = Number(value);

    if (!Number.isFinite(number) || number < 0) {
        return "-";
    }

    const units = [
        [1e18, "EH/s"],
        [1e15, "PH/s"],
        [1e12, "TH/s"],
        [1e9, "GH/s"],
        [1e6, "MH/s"],
        [1e3, "kH/s"],
        [1, "H/s"]
    ];

    for (const [divisor, suffix] of units) {
        if (number >= divisor) {
            return `${(number / divisor).toLocaleString("de-DE", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            })} ${suffix}`;
        }
    }

    return "0 H/s";
}

function formatNumber(value, maximumFractionDigits = 0) {
    const number = Number(value);

    if (!Number.isFinite(number)) {
        return "-";
    }

    return new Intl.NumberFormat("de-DE", {
        maximumFractionDigits
    }).format(number);
}

function formatPercent(value) {
    const number = Number(value);

    if (!Number.isFinite(number)) {
        return "-";
    }

    return `${number.toLocaleString("de-DE", {
        minimumFractionDigits: 3,
        maximumFractionDigits: 3
    })} %`;
}

function formatDuration(seconds) {
    const value = Math.max(0, Number(seconds) || 0);

    const days = Math.floor(value / 86400);
    const hours = Math.floor((value % 86400) / 3600);
    const minutes = Math.floor((value % 3600) / 60);

    const parts = [];

    if (days > 0) {
        parts.push(`${days} T`);
    }

    if (hours > 0 || days > 0) {
        parts.push(`${hours} Std`);
    }

    parts.push(`${minutes} Min`);

    return parts.join(" ");
}

function formatTimestamp(unixTime) {
    const value = Number(unixTime);

    if (!Number.isFinite(value) || value <= 0) {
        return "-";
    }

    return new Date(value * 1000).toLocaleString("de-DE");
}

function shortHash(value) {
    if (!value) {
        return "-";
    }

    const text = String(value);

    if (text.length <= 20) {
        return text;
    }

    return `${text.slice(0, 10)}…${text.slice(-8)}`;
}

function setPoolStatus(state, message) {
    const dot = getElement("pool-status-dot");
    const text = getElement("pool-status-text");

    if (!dot || !text) {
        return;
    }

    dot.classList.remove(
        "is-online",
        "is-warning",
        "is-offline",
        "is-loading"
    );

    dot.classList.add(`is-${state}`);
    text.textContent = message;
}

function applyServerHashrateHistory(payload) {
    const interval = RZOHashrate.rate(payload?.interval_seconds);
    historyInterval = interval && interval >= 1 ? interval * 1000 : 30000;
    hashrateHistory = RZOHashrate.history(payload?.pool, "hashrate_1m");
    lastServerHistoryFetch = Date.now();
    drawHashrateSparkline();
    updateHashrateTrend();
}

function drawHashrateSparkline() {
    const canvas = getElement("hashrate-sparkline");
    if (!canvas) return;
    const rect=canvas.getBoundingClientRect(), dpr=window.devicePixelRatio || 1;
    const w=Math.max(1,Math.round(rect.width)), h=Math.max(1,Math.round(rect.height));
    canvas.width=Math.round(w*dpr); canvas.height=Math.round(h*dpr);
    const ctx=canvas.getContext("2d");
    if(!ctx)return;
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
    const end=RZOHashrate.now(),start=end-HASH_HISTORY_RANGE;
    const summary=RZOHashrate.summarize(hashrateHistory,start,end,historyInterval);
    if(!summary.points.length)return;
    const span=summary.max-summary.min||Math.max(summary.max*.05,1);
    const x=p=>(p.t-start)/(end-start)*w;
    const y=p=>h-10-(p.h-summary.min)/span*Math.max(1,h-22);
    ctx.strokeStyle="#f7931a";ctx.fillStyle="#f7931a";ctx.lineWidth=2.5;
    for(const segment of summary.segments){
        ctx.beginPath();
        segment.forEach((p,i)=>i===0?ctx.moveTo(x(p),y(p)):ctx.lineTo(x(p),y(p)));
        ctx.stroke();
        if(segment.length===1){ctx.beginPath();ctx.arc(x(segment[0]),y(segment[0]),2,0,Math.PI*2);ctx.fill();}
    }
}

function updateHashrateTrend() {
    const element=getElement("hashrate-trend");
    if(!element)return;
    element.classList.remove("is-positive","is-negative","is-neutral");
    const snap=RZOHashrate.latest();
    const current=snap?RZOHashrate.poolRate(snap.pool,"hashrate_1m"):null;
    const result=snap?RZOHashrate.trend(hashrateHistory,snap.t,current,60000,historyInterval):null;
    if(!result){element.textContent="Kein 1-Min.-Vergleich";element.classList.add("is-neutral");return;}
    const change=result.change,seconds=Math.round(result.elapsed/1000);
    const formatted=Math.abs(change).toLocaleString("de-DE",{minimumFractionDigits:1,maximumFractionDigits:1});
    element.textContent=Math.abs(change)<.05?`→ stabil · vs. vor ${seconds} s`:`${change>0?"▲":"▼"} ${formatted} % · vs. vor ${seconds} s`;
    element.classList.add(Math.abs(change)<.05?"is-neutral":change>0?"is-positive":"is-negative");
}

function renderPoolHashrates(snapshot) {
    const pool=snapshot?.pool;
    const rates={"hashrate":"hashrate_1m","hashrate-5m":"hashrate_5m","hashrate-15m":"hashrate_15m","hashrate-1h":"hashrate_1hr","hashrate-1d":"hashrate_1d","rzo-mission-hash":"hashrate_5m","rzo-chart-current":"hashrate_5m"};
    for (const [id,key] of Object.entries(rates)) setValue(id,RZOHashrate.formatRate(RZOHashrate.poolRate(pool,key)));
    updateHashrateTrend();
}
window.addEventListener("rzo:pool-status",event=>renderPoolHashrates(event.detail));

async function refreshDashboard() {
    if(refreshInProgress)return;
    refreshInProgress=true;
    try {
        setPoolStatus("warning", "Pool wird aktualisiert");

        const pool = await RZOHashrate.status();
        renderPoolHashrates(RZOHashrate.latest());

        const downstream = pool.downstream ?? {};
        const nestedStats = downstream.stats ?? {};

        const stats = {
            ...downstream,
            ...nestedStats,

            best_share:
                downstream.totals?.best_share ??
                nestedStats.best_share ??
                downstream.best_share,

            last_share:
                downstream.totals?.last_share ??
                nestedStats.last_share ??
                downstream.last_share,

            delivered_hash_days:
                downstream.totals?.delivered_hash_days ??
                nestedStats.delivered_hash_days ??
                downstream.delivered_hash_days
        };

        const accepted = Number(stats.accepted_shares) || 0;
        const rejected = Number(stats.rejected_shares) || 0;
        const totalShares = accepted + rejected;

        const rejectRate =
            totalShares > 0
                ? rejected / totalShares * 100
                : 0;

        let liveCounts = null;

        try {
            liveCounts = await fetchJson("/pool/live-counts");
        } catch (_) {
            liveCounts = null;
        }

        const activeUsers = Number(
            liveCounts?.active_users ??
            downstream.users ??
            downstream.user_count ??
            0
        );

        const activeSessions = Number(
            liveCounts?.active_sessions ??
            downstream.session_count ??
            downstream.sessions ??
            0
        );

        const activeWorkers = Number(
            liveCounts?.active_workers ??
            activeSessions
        );

        setValue("users", formatNumber(activeUsers));
        setValue("workers", formatNumber(activeWorkers));
        setValue("sessions", formatNumber(activeSessions));
        setValue("idle", formatNumber((downstream.idle ?? downstream.idle_count)));

        setValue("accepted-shares", formatNumber(accepted));
        setValue("rejected-shares", formatNumber(rejected));
        setValue("reject-rate", formatPercent(rejectRate));
        setValue("sps", formatNumber(stats.sps_1m, 3));

        setValue("blocks", formatNumber(pool.block_count));
        setValue("best-share", formatDifficulty(stats.best_share));
        setValue("last-share", formatTimestamp(stats.last_share));
        setValue("uptime", formatDuration(pool.uptime_secs));

        setValue("sessions-detail", formatNumber((downstream.sessions ?? downstream.session_count)));
        setValue(
            "disconnected",
            formatNumber((downstream.disconnected ?? downstream.disconnected_count))
        );
        setValue("idle-detail", formatNumber((downstream.idle ?? downstream.idle_count)));
        setValue("last-block-hash", shortHash(pool.last_block_hash));

        if (
            lastServerHistoryFetch === 0 ||
            Date.now() - lastServerHistoryFetch >= 30000
        ) {
            try {
                const history = await RZOHashrate.poolHistory();

                applyServerHashrateHistory(history);
            } catch (_) {
                // History-Fehler darf die Live-Anzeige nicht stoppen.
            }
        }

        updateHashrateTrend();

        lastSuccessfulUpdate = Date.now();

        setPoolStatus("online", "Pool online");

        setValue(
            "last-updated",
            `Aktualisiert: ${new Date().toLocaleTimeString("de-DE")}`,
            false
        );
    } catch (error) {
        console.error("RZO-API-Fehler:", error);

        const secondsSinceSuccess =
            lastSuccessfulUpdate > 0
                ? Math.floor((Date.now() - lastSuccessfulUpdate) / 1000)
                : null;

        if (
            secondsSinceSuccess !== null &&
            secondsSinceSuccess < 30
        ) {
            setPoolStatus("warning", "Pooldaten verzögert");
        } else {
            setPoolStatus("offline", "Pool nicht erreichbar");
        }

        setValue(
            "last-updated",
            `API-Fehler: ${error.message}`,
            false
        );
    } finally {refreshInProgress=false;}
}

document.addEventListener("DOMContentLoaded", () => {
    setPoolStatus("loading", "Pool wird geprüft");
    refreshDashboard();

    window.setInterval(refreshDashboard, REFRESH_INTERVAL);
    document.addEventListener("visibilitychange",()=>{if(!document.hidden)refreshDashboard();});
    window.addEventListener("resize", drawHashrateSparkline);
});
