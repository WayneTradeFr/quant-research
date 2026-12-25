//+------------------------------------------------------------------+
//|  SuperTrend_ER_EA_v3.mq5                                         |
//|  v3 = v2 + 3 optional modules (all disabled by default)          |
//|                                                                  |
//|  BASE (identical to v2)                                          |
//|   - SuperTrend on InpSignalTF (M30), stop-and-reverse on flip    |
//|   - SL = SuperTrend line, trailing on the line                   |
//|   - optional filters: ER / ADX, DEMA (signal TF)                 |
//|   - immediate entry or on 1st M5 close confirming the flip       |
//|                                                                  |
//|  MODULE 1 - RISK CONTROL                                         |
//|   - InpMinLots = 0: no size floor, the actual risk per trade     |
//|     equals InpRiskPct (otherwise the floor distorts it)          |
//|   - InpUseDDScaling: risk on NEW trades is reduced linearly      |
//|     when equity is below its peak:                               |
//|     x1 at InpDDStart %  ->  x InpDDMinMult at InpDDFull %        |
//|                                                                  |
//|  MODULE 2 - PYRAMIDING                                           |
//|   - after entry, add a position at each step of                  |
//|     +InpPyramidStepR x R (R = entry -> initial SL distance),     |
//|     max InpPyramidMax adds, InpPyramidRiskPct risk per add       |
//|     (computed on price -> current SL = ST line distance)         |
//|   - InpPyramidNeedBE: only add if the SL is at least at the      |
//|     entry point (initial position risk-free)                     |
//|   - netting (futures): adds merge into the single position;      |
//|     hedging (CFD): separate positions, same SL                   |
//|                                                                  |
//|  MODULE 3 - TREND RE-ENTRY                                       |
//|   - flat, SuperTrend unchanged (no flip), filters OK: entry if   |
//|     the last signal-TF close exceeds the highest (long) /        |
//|     lowest (short) of the previous InpReentryLookback bars.      |
//|     Max InpMaxReentries per trend.                               |
//|                                                                  |
//|  MODULE 4 - RANGE PAUSE (v3.10)                                  |
//|   - InpUseRangePause: no NEW entry (flip or re-entry) when a     |
//|     range is detected. Open positions are untouched              |
//|     (normal trailing / exit).                                    |
//|   - range = all enabled conditions are true:                     |
//|       flips >= InpRangeMinFlips over InpRangeLookback bars,      |
//|       flat line >= InpRangeFlatBars bars before the bar,         |
//|       ER < InpRangeERMax  (0 = condition ignored)                |
//|                                                                  |
//|  LINEAR REGRESSION FILTER (v3.20) - DEMA alternative             |
//|   - InpUseLinReg: slope of the linear regression of the last     |
//|     InpLRLength signal-TF closes. Longs if slope > 0, shorts     |
//|     if slope < 0. InpLRMinR: minimum |Pearson R|.                |
//|   - exclusive with DEMA (set InpDEMAPeriod = 0)                  |
//|                                                                  |
//|  PULLBACK ENTRY (v3.30) - alternative to M5 entry                |
//|   - InpUsePullbackEntry: after a flip, do not enter right away: |
//|     wait for a bounce of InpPullbackATR x ATR from the flip      |
//|     extreme, then a resumption candle (see HandlePullback).     |
//|     SL unchanged = SuperTrend line, so a shorter SL distance    |
//|     and a larger size at equal risk. Exclusive with              |
//|     InpUseM5Entry.                                               |
//|                                                                  |
//|  PYRAMIDING ON PULLBACK (v3.40)                                  |
//|   - InpPyramidOnPullback: replaces the R steps. Add when the     |
//|     winning trade (already InpPyramidMinProfitR x R in profit)   |
//|     pulls back by InpPyramidPullbackATR x ATR then resumes       |
//|     (entry-TF candle in the trade direction).                    |
//|     InpPyramidMax, InpPyramidRiskPct and InpPyramidNeedBE        |
//|     still apply; InpPyramidStepR is no longer used.              |
//|                                                                  |
//|  To reproduce v2: modules off and InpMinLots = 1.0               |
//+------------------------------------------------------------------+
#property copyright "SuperTrend ER EA v3"
#property version   "3.40"
#property strict

#include <Trade\Trade.mqh>

enum ENUM_REGIME_FILTER
{
   FILTER_NONE   = 0,  // None (bare SuperTrend)
   FILTER_ER     = 1,  // Efficiency Ratio
   FILTER_ADX    = 2,  // ADX
   FILTER_ER_ADX = 3   // ER and ADX
};

enum ENUM_ST_SOURCE
{
   ST_SRC_HL2   = 0,   // (High+Low)/2
   ST_SRC_CLOSE = 1    // Close
};

input group "Timeframes"
input ENUM_TIMEFRAMES InpSignalTF     = PERIOD_M30;    // SuperTrend signal TF
input ENUM_TIMEFRAMES InpEntryTF      = PERIOD_M5;     // Entry / tracking TF (M5)

input group "SuperTrend"
input int             InpATRPeriod    = 25;            // ATR period (Wilder)
input double          InpMult         = 3.0;           // ATR multiplier
input ENUM_ST_SOURCE  InpSource       = ST_SRC_CLOSE;  // Source

input group "Regime filter (ER / ADX)"
input ENUM_REGIME_FILTER InpFilter    = FILTER_NONE;   // Filter
input int             InpERPeriod     = 20;            // ER period
input double          InpERThreshold  = 0.30;          // ER threshold (enter if ER > threshold)
input int             InpADXPeriod    = 14;            // ADX period
input double          InpADXThreshold = 22.0;          // ADX threshold (enter if ADX > threshold)

input group "DEMA trend filter (signal TF)"
input int             InpDEMAPeriod   = 250;           // DEMA period (0 = disabled)

input group "Linear regression trend filter (DEMA ALTERNATIVE)"
input bool            InpUseLinReg    = false;         // Enable (set InpDEMAPeriod = 0)
input int             InpLRLength     = 100;           // Regression length (bars)
input double          InpLRMinR       = 0.0;           // Minimum |Pearson R| (0 = ignored)

input group "M5 entry"
input bool            InpUseM5Entry   = false;          // Enter on M5 close confirming the flip
input int             InpMaxWaitM5    = 7;             // Max M5 candles to wait
input bool            InpEnterOnTimeout = false;       // Enter anyway if no confirmation

input group "Pullback entry (ALTERNATIVE to M5 entry)"
input bool            InpUsePullbackEntry = true;     // Enter on the bounce after the flip (exclusive with M5)
input double          InpPullbackATR      = 0.5;       // Required bounce (x signal-TF ATR)
input int             InpPullbackMaxBars  = 12;        // Max wait (in signal-TF bars)

input group "Direction"
input bool            InpAllowLong    = true;          // Allow longs
input bool            InpAllowShort   = true;          // Allow shorts

input group "Risk (module 1)"
input double          InpRiskPct      = 0.5;           // Risk per trade (% of balance)
input double          InpMinLots      = 0.0;           // Size floor (0 = none)
input double          InpMaxLots      = 10.0;          // Max size
input double          InpTP_R         = 0.0;           // TP in multiples of R (0 = no TP)
input bool            InpUseDDScaling = false;         // Reduce risk in drawdown
input double          InpDDStart      = 2.0;          // DD (%) where reduction starts
input double          InpDDFull       = 5.0;          // DD (%) where reduction is maximal
input double          InpDDMinMult    = 0.25;          // Minimum risk multiplier

input group "Pyramiding (module 2)"
input bool            InpUsePyramid   = true;         // Enable pyramiding
input int             InpPyramidMax   = 3;             // Max number of adds
input double          InpPyramidStepR = 2.0;           // Add step (multiple of R)
input double          InpPyramidRiskPct = 0.25;        // Risk per add (% of balance)
input bool            InpPyramidNeedBE  = true;       // Add only if SL at entry point or better
input bool            InpPyramidOnPullback = true;    // Add on winning-trade pullback (replaces R steps)
input double          InpPyramidPullbackATR = 0.5;     // Required pullback (x signal-TF ATR) before adding
input double          InpPyramidMinProfitR  = 2.0;     // Minimum open profit (in R) to allow an add

input group "Re-entry (module 3)"
input bool            InpUseReentry   = false;         // Enable trend re-entry
input int             InpReentryLookback = 21;         // Bars for highest / lowest
input int             InpMaxReentries = 1;             // Max re-entries per trend

input group "Range pause (module 4)"
input bool            InpUseRangePause = false;        // Block new entries in a range
input int             InpRangeLookback = 40;           // Window (bars) to count flips
input int             InpRangeMinFlips = 2;            // Minimum flips in window (0 = ignored)
input int             InpRangeFlatBars = 0;            // SuperTrend flat for at least N bars (0 = ignored)
input double          InpRangeERMax    = 0.0;          // Maximum ER: range if ER < value (0 = ignored)

input group "Execution"
input long            InpMagic        = 20261016;      // Magic number
input int             InpDeviation    = 10;            // Max deviation (points)
input int             InpWarmupBars   = 800;           // History bars for SuperTrend recalculation

input group "Optimisation criterion (OnTester) - do NOT optimise"
input int             InpOptMinTrades = 200;           // Min trades (otherwise rejected)
input double          InpOptMinPF     = 1.10;          // Min PF (otherwise score x0.5)

CTrade   g_trade;
int      g_hADX  = INVALID_HANDLE;
int      g_hDEMA = INVALID_HANDLE;

datetime g_lastSigBar   = 0;
datetime g_lastEntryBar = 0;

// signal awaiting M5 confirmation
int      g_pendDir  = 0;
double   g_pendLine = 0.0;
int      g_pendBars = 0;

// pullback-mode state
double   g_pendExtreme   = 0.0;   // lowest (short) / highest (long) since the flip
double   g_pendATR       = 0.0;   // signal-TF ATR at the flip
int      g_pendPhase     = 0;     // 0 = waiting for bounce, 1 = bounce reached, waiting for resumption
double   g_pendPrevClose = 0.0;   // previous entry-candle close
int      g_pendMaxBars   = 0;     // max entry-TF candles

// current trade group (pyramiding)
int      g_grpDir      = 0;
double   g_grpEntry    = 0.0;
double   g_grpRiskDist = 0.0;
int      g_grpAdds     = 0;

// pyramiding on pullback
double   g_grpExtreme   = 0.0;   // highest (long) / lowest (short) since entry or last add
int      g_pyrPhase     = 0;     // 0 = tracking extreme, 1 = pullback reached, waiting for resumption
double   g_pyrPrevClose = 0.0;   // previous entry-candle close
double   g_atrSig       = 0.0;   // latest signal-TF ATR

// re-entries in the current trend
int      g_reentries   = 0;

// equity peak (drawdown risk reduction)
double   g_peakEq      = 0.0;

// counters (log)
int      g_cFlips = 0, g_cBlockedFilter = 0, g_cBlockedDEMA = 0;
int      g_cArmed = 0, g_cConfirmed = 0, g_cTimeoutSkip = 0, g_cTimeoutEnter = 0, g_cCancelledFlip = 0;
int      g_cPBArmed = 0, g_cPBEntered = 0, g_cPBTimeout = 0, g_cPBInvalid = 0;
int      g_cAdds = 0, g_cReentry = 0, g_cBlockedRange = 0, g_cBlockedLR = 0;

//+------------------------------------------------------------------+
int OnInit()
{
   if(InpATRPeriod < 2 || InpERPeriod < 2 || InpMult <= 0.0 || InpWarmupBars < 200
      || InpMinLots < 0.0 || InpMinLots > InpMaxLots || InpMaxWaitM5 < 1 || InpDEMAPeriod < 0
      || InpRiskPct <= 0.0 || InpReentryLookback < 2 || InpMaxReentries < 0
      || InpPyramidMax < 0 || InpPyramidStepR <= 0.0 || InpPyramidRiskPct <= 0.0
      || InpDDFull <= InpDDStart || InpDDMinMult <= 0.0 || InpDDMinMult > 1.0)
   {
      Print("Invalid parameters.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if(InpUseLinReg && (InpDEMAPeriod > 0 || InpLRLength < 10 || InpLRMinR < 0.0 || InpLRMinR > 1.0))
   {
      Print("Linear regression: set InpDEMAPeriod = 0 (DEMA OR regression, not both), InpLRLength >= 10 and 0 <= InpLRMinR <= 1.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if(InpPyramidOnPullback && (InpPyramidPullbackATR <= 0.0 || InpPyramidMinProfitR < 0.0))
   {
      Print("Pyramiding on pullback: InpPyramidPullbackATR must be > 0 and InpPyramidMinProfitR >= 0.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if(InpUsePullbackEntry && (InpUseM5Entry || InpPullbackATR <= 0.0 || InpPullbackMaxBars < 1))
   {
      Print("Pullback: disable InpUseM5Entry (exclusive modes), InpPullbackATR > 0 and InpPullbackMaxBars >= 1.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if((InpUseM5Entry || InpUsePyramid || InpUsePullbackEntry) && PeriodSeconds(InpEntryTF) > PeriodSeconds(InpSignalTF))
   {
      Print("Entry TF must be less than or equal to signal TF.");
      return INIT_PARAMETERS_INCORRECT;
   }

   g_trade.SetExpertMagicNumber(InpMagic);
   g_trade.SetDeviationInPoints(InpDeviation);
   g_trade.SetTypeFillingBySymbol(_Symbol);

   if(InpFilter == FILTER_ADX || InpFilter == FILTER_ER_ADX)
   {
      g_hADX = iADX(_Symbol, InpSignalTF, InpADXPeriod);
      if(g_hADX == INVALID_HANDLE) { Print("Failed to create ADX handle."); return INIT_FAILED; }
   }
   if(InpDEMAPeriod > 0)
   {
      g_hDEMA = iDEMA(_Symbol, InpSignalTF, InpDEMAPeriod, 0, PRICE_CLOSE);
      if(g_hDEMA == INVALID_HANDLE) { Print("Failed to create DEMA handle."); return INIT_FAILED; }
   }

   g_peakEq = AccountInfoDouble(ACCOUNT_EQUITY);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(g_hADX  != INVALID_HANDLE) IndicatorRelease(g_hADX);
   if(g_hDEMA != INVALID_HANDLE) IndicatorRelease(g_hDEMA);
   PrintFormat("STATS flips=%d | filter-blocked=%d | DEMA-blocked=%d | M5-armed=%d | confirmed=%d | timeout-cancelled=%d | timeout-entered=%d | cancelled (reverse flip)=%d | pyramid adds=%d | re-entries=%d | range-blocked=%d | regression-blocked=%d | pullback armed=%d entered=%d timeout=%d invalidated=%d",
               g_cFlips, g_cBlockedFilter, g_cBlockedDEMA, g_cArmed, g_cConfirmed,
               g_cTimeoutSkip, g_cTimeoutEnter, g_cCancelledFlip, g_cAdds, g_cReentry, g_cBlockedRange, g_cBlockedLR, g_cPBArmed, g_cPBEntered, g_cPBTimeout, g_cPBInvalid);
}

//+------------------------------------------------------------------+
double RoundTick(double p)
{
   double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(ts <= 0.0) return NormalizeDouble(p, _Digits);
   return NormalizeDouble(MathRound(p / ts) * ts, _Digits);
}

//+------------------------------------------------------------------+
//| Recompute SuperTrend from signal-TF history                      |
//| Bar 0 = forming (ignored), bar 1 = last closed.                  |
//| Extra outputs for re-entry: close1, hiPrev, loPrev (highest /     |
//| lowest of the InpReentryLookback bars before bar 1).             |
//|                                                                  |
//+------------------------------------------------------------------+
bool ComputeSignals(int &trend1, int &trend2, double &line1, double &er,
                    double &close1, double &hiPrev, double &loPrev,
                    int &flipsRecent, int &flatPrev, double &atrOut)
{
   atrOut      = 0.0; // Signal-TF ATR (Wilder) at the closed bar
   flipsRecent = 0;   // flips in the InpRangeLookback bars BEFORE the closed bar
   flatPrev    = 0;   // consecutive bars where the line was flat, before the closed bar
   int flatCnt = 0;
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int n = CopyRates(_Symbol, InpSignalTF, 0, InpWarmupBars, r);
   if(n < InpATRPeriod + InpERPeriod + InpReentryLookback + 50) return false;

   int last = n - 2;                            // last closed bar

   double atr = 0.0, sumTR = 0.0;
   double up = 0.0, dn = 0.0;
   int    trCur = 1, trPrev = 1;

   for(int i = 1; i <= last; i++)
   {
      if(i == last) flatPrev = flatCnt;          // line state before the closed bar

      double trv = MathMax(r[i].high - r[i].low,
                   MathMax(MathAbs(r[i].high - r[i-1].close),
                           MathAbs(r[i].low  - r[i-1].close)));

      if(i <= InpATRPeriod)
      {
         sumTR += trv;
         if(i < InpATRPeriod) continue;
         atr = sumTR / InpATRPeriod;
      }
      else
         atr = (atr * (InpATRPeriod - 1) + trv) / InpATRPeriod;

      double src = (InpSource == ST_SRC_HL2) ? (r[i].high + r[i].low) / 2.0 : r[i].close;
      double nUp = src - InpMult * atr;
      double nDn = src + InpMult * atr;

      if(i == InpATRPeriod)
      {
         up = nUp; dn = nDn; trCur = 1; trPrev = 1;
      }
      else
      {
         double pc  = r[i-1].close;
         double oUp = up, oDn = dn;
         if(pc > oUp) nUp = MathMax(nUp, oUp);
         if(pc < oDn) nDn = MathMin(nDn, oDn);

         int tNew = trCur;
         if(trCur == -1 && r[i].close > oDn)      tNew = 1;
         else if(trCur == 1 && r[i].close < oUp)  tNew = -1;

         bool flipped = (tNew != trCur);
         bool flat    = (tNew == 1) ? (nUp == oUp) : (nDn == oDn);   // line unchanged

         trPrev = trCur;
         trCur  = tNew;
         up = nUp; dn = nDn;

         if(flipped)
         {
            flatCnt = 0;
            if(i >= last - InpRangeLookback && i < last) flipsRecent++;
         }
         else if(flat) flatCnt++;
         else          flatCnt = 0;
      }
   }

   trend1 = trCur;
   trend2 = trPrev;
   line1  = (trCur == 1) ? up : dn;

   er = 0.0;
   if(last - InpERPeriod >= 1)
   {
      double change = MathAbs(r[last].close - r[last - InpERPeriod].close);
      double path   = 0.0;
      for(int k = last - InpERPeriod + 1; k <= last; k++)
         path += MathAbs(r[k].close - r[k-1].close);
      er = (path > 0.0) ? change / path : 0.0;
   }

   // extremes of bars before the closed bar (for re-entry)
   close1 = r[last].close;
   int from = MathMax(1, last - InpReentryLookback);
   hiPrev = r[from].high;
   loPrev = r[from].low;
   for(int k = from + 1; k < last; k++)
   {
      if(r[k].high > hiPrev) hiPrev = r[k].high;
      if(r[k].low  < loPrev) loPrev = r[k].low;
   }
   atrOut = atr;
   return true;
}

//+------------------------------------------------------------------+
//| Range detection: all enabled conditions must be true             |
//| (recent flips, flat line, low ER). No condition enabled =        |
//| never a range.                                                   |
//+------------------------------------------------------------------+
bool RangeDetected(const double er, const int flips, const int flat)
{
   if(!InpUseRangePause) return false;
   bool any = false, ok = true;
   if(InpRangeMinFlips > 0)  { any = true; ok = ok && (flips >= InpRangeMinFlips); }
   if(InpRangeFlatBars > 0)  { any = true; ok = ok && (flat  >= InpRangeFlatBars); }
   if(InpRangeERMax > 0.0)   { any = true; ok = ok && (er < InpRangeERMax); }
   return (any && ok);
}

//+------------------------------------------------------------------+
bool FilterOK(const double er)
{
   bool okER  = true;
   bool okADX = true;

   if(InpFilter == FILTER_ER || InpFilter == FILTER_ER_ADX)
      okER = (er > InpERThreshold);

   if(InpFilter == FILTER_ADX || InpFilter == FILTER_ER_ADX)
   {
      double a[1];
      if(CopyBuffer(g_hADX, 0, 1, 1, a) != 1) return false;
      okADX = (a[0] > InpADXThreshold);
   }
   return (okER && okADX);
}

//+------------------------------------------------------------------+
//| Linear-regression trend filter (signal TF)                       |
//| Regression of the last InpLRLength closed closes:                |
//|   long allowed if slope > 0, short allowed if slope < 0.         |
//|   InpLRMinR > 0: also require |Pearson R| >= InpLRMinR           |
//| Computed on closed bars only (no repaint).                       |
//+------------------------------------------------------------------+
bool LROK(const int dir)
{
   if(!InpUseLinReg) return true;

   double y[];
   ArraySetAsSeries(y, false);                 // y[0] = the oldest
   int n = InpLRLength;
   if(CopyClose(_Symbol, InpSignalTF, 1, n, y) != n) return false;

   double sx = 0.0, sy = 0.0, sxy = 0.0, sxx = 0.0, syy = 0.0;
   for(int i = 0; i < n; i++)
   {
      double x = (double)i;
      sx  += x;
      sy  += y[i];
      sxy += x * y[i];
      sxx += x * x;
      syy += y[i] * y[i];
   }
   double dx = n * sxx - sx * sx;
   double dy = n * syy - sy * sy;
   if(dx <= 0.0) return false;

   double cov   = n * sxy - sx * sy;
   double slope = cov / dx;

   if(InpLRMinR > 0.0)
   {
      if(dy <= 0.0) return false;
      double r = cov / MathSqrt(dx * dy);
      if(MathAbs(r) < InpLRMinR) return false;
   }
   return (dir == 1) ? (slope > 0.0) : (slope < 0.0);
}

//+------------------------------------------------------------------+
bool DEMAOK(const int dir)
{
   if(InpDEMAPeriod <= 0) return true;
   double d[1];
   if(CopyBuffer(g_hDEMA, 0, 1, 1, d) != 1) return false;
   double c = iClose(_Symbol, InpSignalTF, 1);
   if(c <= 0.0) return false;
   return (dir == 1) ? (c > d[0]) : (c < d[0]);
}

//+------------------------------------------------------------------+
//| EA positions on this symbol (netting: 1, hedging: n)             |
//| Returns the count; ticket/dir/sl/tp = first position             |
//+------------------------------------------------------------------+
int CountPositions(ulong &ticket, int &dir, double &sl, double &tp)
{
   int c = 0;
   ticket = 0; dir = 0; sl = 0.0; tp = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      if(c == 0)
      {
         ticket = tk;
         dir    = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
         sl     = PositionGetDouble(POSITION_SL);
         tp     = PositionGetDouble(POSITION_TP);
      }
      c++;
   }
   return c;
}

void CloseAll()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      g_trade.PositionClose(tk);
   }
   g_grpDir = 0;
}

//+------------------------------------------------------------------+
//| Risk multiplier based on equity drawdown                         |
//+------------------------------------------------------------------+
double RiskMult()
{
   if(!InpUseDDScaling || g_peakEq <= 0.0) return 1.0;
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double dd = (g_peakEq - eq) / g_peakEq * 100.0;
   if(dd <= InpDDStart) return 1.0;
   double t = MathMin(1.0, (dd - InpDDStart) / (InpDDFull - InpDDStart));
   return 1.0 - t * (1.0 - InpDDMinMult);
}

//+------------------------------------------------------------------+
double CalcLots(const double stopDist, const double riskPct, const bool applyFloor)
{
   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickVal  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE_LOSS);
   if(tickVal <= 0.0) tickVal = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   if(tickSize <= 0.0 || tickVal <= 0.0 || stopDist <= 0.0) return 0.0;

   double risk       = AccountInfoDouble(ACCOUNT_BALANCE) * riskPct / 100.0 * RiskMult();
   double lossPerLot = stopDist / tickSize * tickVal;
   double lots       = risk / lossPerLot;

   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(step <= 0.0) step = 1.0;

   if(applyFloor && InpMinLots > 0.0) lots = MathMax(lots, InpMinLots);
   lots = MathMin(lots, MathMin(InpMaxLots, vmax));
   lots = MathFloor(lots / step + 1e-9) * step;
   if(lots < vmin) return 0.0;

   int digits = (int)MathMax(0.0, MathCeil(-MathLog10(step)));
   return NormalizeDouble(lots, digits);
}

//+------------------------------------------------------------------+
//| Open a position. isAdd = pyramid add (line = current SL)         |
//+------------------------------------------------------------------+
bool OpenTrade(const int dir, const double line, const bool isAdd)
{
   double price = (dir == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK)
                             : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = RoundTick(line);

   if(dir == 1  && sl >= price) return false;   // invalid SL (price below the line)
   if(dir == -1 && sl <= price) return false;

   double dist = MathAbs(price - sl);
   double lots = CalcLots(dist, isAdd ? InpPyramidRiskPct : InpRiskPct, !isAdd);
   if(lots <= 0.0)
   {
      PrintFormat("Trade skipped: size < minimum (SL dist = %.2f)", dist);
      return false;
   }

   double tp = 0.0;
   if(isAdd)
   {
      ulong tk; int d; double s, t;
      if(CountPositions(tk, d, s, t) > 0) tp = t;      // keep the existing TP
   }
   else if(InpTP_R > 0.0)
      tp = RoundTick(price + dir * InpTP_R * dist);

   string cmt = isAdd ? "ST_V3_ADD" : "ST_V3";
   bool ok = (dir == 1) ? g_trade.Buy (lots, _Symbol, price, sl, tp, cmt)
                        : g_trade.Sell(lots, _Symbol, price, sl, tp, cmt);
   if(!ok)
   {
      PrintFormat("Order rejected: %d / %s", g_trade.ResultRetcode(), g_trade.ResultRetcodeDescription());
      return false;
   }

   if(isAdd)
   {
      g_grpAdds++;
      g_cAdds++;
      g_pyrPhase     = 0;        // after an add, reset for the next pullback
      g_grpExtreme   = price;
      g_pyrPrevClose = price;
   }
   else
   {
      g_grpDir      = dir;
      g_grpEntry    = price;
      g_grpRiskDist = dist;
      g_grpAdds     = 0;
      g_grpExtreme  = price;     // extreme tracking for pyramiding on pullback
      g_pyrPhase    = 0;
      g_pyrPrevClose = price;
   }
   return true;
}

//+------------------------------------------------------------------+
//| SL trailing on the SuperTrend line (all positions)               |
//+------------------------------------------------------------------+
void TrailAll(const int dir, const double line)
{
   double newSL = RoundTick(line);
   double bid   = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask   = SymbolInfoDouble(_Symbol, SYMBOL_ASK);

   if(dir == 1  && newSL >= bid) { CloseAll(); return; }   // price already below the line
   if(dir == -1 && newSL <= ask) { CloseAll(); return; }

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;

      double curSL = PositionGetDouble(POSITION_SL);
      double curTP = PositionGetDouble(POSITION_TP);
      if(dir == 1  && curSL != 0.0 && newSL <= curSL) continue;   // ratchet: never backwards
      if(dir == -1 && curSL != 0.0 && newSL >= curSL) continue;
      g_trade.PositionModify(tk, newSL, curTP);
   }
}

//+------------------------------------------------------------------+
//| Trigger a signal: immediate entry or M5 arming                   |
//+------------------------------------------------------------------+
void FireSignal(const int dir, const double line, const double atrVal = 0.0)
{
   if(InpUsePullbackEntry && atrVal > 0.0)
   {
      // pullback mode: wait for a bounce (short) / pullback (long) before entering
      g_pendDir       = dir;
      g_pendLine      = line;
      g_pendBars      = 0;
      g_pendATR       = atrVal;
      g_pendPhase     = 0;
      g_pendExtreme   = (dir == -1) ? iLow(_Symbol, InpSignalTF, 1) : iHigh(_Symbol, InpSignalTF, 1);
      g_pendPrevClose = 0.0;
      g_pendMaxBars   = InpPullbackMaxBars * (int)(PeriodSeconds(InpSignalTF) / PeriodSeconds(InpEntryTF));
      g_lastEntryBar  = iTime(_Symbol, InpEntryTF, 0);
      g_cPBArmed++;
      return;
   }

   if(!InpUseM5Entry)
   {
      OpenTrade(dir, line, false);
   }
   else
   {
      g_pendDir      = dir;
      g_pendLine     = line;
      g_pendBars     = 0;
      g_lastEntryBar = iTime(_Symbol, InpEntryTF, 0);
      g_cArmed++;
   }
}

//+------------------------------------------------------------------+
//| New signal-TF bar                                                |
//+------------------------------------------------------------------+
void OnNewSignalBar()
{
   int    trend1 = 0, trend2 = 0;
   double line1 = 0.0, er = 0.0, close1 = 0.0, hiPrev = 0.0, loPrev = 0.0;
   int    flipsRecent = 0, flatPrev = 0;
   double atrNow = 0.0;
   if(!ComputeSignals(trend1, trend2, line1, er, close1, hiPrev, loPrev, flipsRecent, flatPrev, atrNow)) return;
   g_atrSig = atrNow;                                  // used by pyramiding on pullback
   bool inRange = RangeDetected(er, flipsRecent, flatPrev);

   // pending signal expired (SuperTrend flipped back) or line to update
   if(g_pendDir != 0)
   {
      if(trend1 != g_pendDir) { g_pendDir = 0; g_cCancelledFlip++; }
      else                     g_pendLine = line1;
   }

   ulong  ticket = 0;
   int    pdir   = 0;
   double psl = 0.0, ptp = 0.0;
   bool   hasPos = (CountPositions(ticket, pdir, psl, ptp) > 0);
   if(!hasPos) g_grpDir = 0;

   // 1) Open-position management
   if(hasPos)
   {
      if(trend1 != pdir)
      {
         CloseAll();                                 // opposite flip = exit
         hasPos = false;
      }
      else
         TrailAll(pdir, line1);                      // trailing on SuperTrend
   }

   // 2) Flip: new signal
   bool flip = (trend1 != trend2);
   if(flip) g_reentries = 0;

   if(!hasPos && flip)
   {
      g_cFlips++;
      if(trend1 == 1  && !InpAllowLong)  return;
      if(trend1 == -1 && !InpAllowShort) return;
      if(inRange)              { g_cBlockedRange++;  return; }
      if(!FilterOK(er))        { g_cBlockedFilter++; return; }
      if(!DEMAOK(trend1))      { g_cBlockedDEMA++;   return; }
      if(!LROK(trend1))        { g_cBlockedLR++;     return; }
      FireSignal(trend1, line1, atrNow);
      return;
   }

   // 3) Trend re-entry (flat, no flip, nothing pending)
   if(InpUseReentry && !hasPos && !flip && g_pendDir == 0 && g_reentries < InpMaxReentries)
   {
      if(trend1 == 1  && !InpAllowLong)  return;
      if(trend1 == -1 && !InpAllowShort) return;

      bool breakout = (trend1 == 1) ? (close1 > hiPrev) : (close1 < loPrev);
      if(!breakout) return;
      if(inRange) { g_cBlockedRange++; return; }
      if(!FilterOK(er)) return;
      if(!DEMAOK(trend1)) return;
      if(!LROK(trend1)) return;

      g_reentries++;
      g_cReentry++;
      FireSignal(trend1, line1, atrNow);
   }
}

//+------------------------------------------------------------------+
//| Pullback mode (called at each entry-TF close)                    |
//|  phase 0: track the lowest (short) / highest (long) since the   |
//|            flip, until a bounce of InpPullbackATR x ATR          |
//|  phase 1: enter on the 1st candle resuming in the flip           |
//|            direction and closing below the previous (short) /    |
//|            above it (long)                                       |
//|  cancelled if price closes beyond the SuperTrend line, or       |
//|  after InpPullbackMaxBars signal-TF bars with no entry           |
//+------------------------------------------------------------------+
void HandlePullback(const MqlRates &b)
{
   bool isShort = (g_pendDir == -1);

   // invalidation: close beyond the SuperTrend line (SL)
   if((isShort && b.close >= g_pendLine) || (!isShort && b.close <= g_pendLine))
   {
      g_cPBInvalid++;
      g_pendDir = 0;
      return;
   }

   double need = InpPullbackATR * g_pendATR;

   if(g_pendPhase == 0)
   {
      bool rebound = isShort ? (b.high >= g_pendExtreme + need)
                             : (b.low  <= g_pendExtreme - need);
      if(rebound)
         g_pendPhase = 1;
      else
      {
         // no bounce yet: the extreme keeps extending
         if(isShort) { if(b.low  < g_pendExtreme) g_pendExtreme = b.low;  }
         else        { if(b.high > g_pendExtreme) g_pendExtreme = b.high; }
      }
   }
   else
   {
      bool resume = isShort ? (b.close < b.open && b.close < g_pendPrevClose)
                            : (b.close > b.open && b.close > g_pendPrevClose);
      if(resume)
      {
         g_cPBEntered++;
         OpenTrade(g_pendDir, g_pendLine, false);
         g_pendDir = 0;
         return;
      }
   }

   g_pendPrevClose = b.close;

   if(g_pendBars >= g_pendMaxBars)
   {
      g_cPBTimeout++;
      g_pendDir = 0;
   }
}

//+------------------------------------------------------------------+
//| M5 confirmation of an armed signal                               |
//+------------------------------------------------------------------+
void HandlePending()
{
   if(g_pendDir == 0) return;

   ulong  tk = 0; int d = 0; double s = 0.0, t = 0.0;
   if(CountPositions(tk, d, s, t) > 0) { g_pendDir = 0; return; }   // already in a position

   MqlRates r[];
   if(CopyRates(_Symbol, InpEntryTF, 1, 1, r) != 1) return;         // last closed candle
   g_pendBars++;

   if(InpUsePullbackEntry) { HandlePullback(r[0]); return; }

   bool confirm = (g_pendDir == 1) ? (r[0].close > r[0].open)
                                   : (r[0].close < r[0].open);

   if(confirm)
   {
      g_cConfirmed++;
      OpenTrade(g_pendDir, g_pendLine, false);
      g_pendDir = 0;
      return;
   }

   if(g_pendBars >= InpMaxWaitM5)
   {
      if(InpEnterOnTimeout) { g_cTimeoutEnter++; OpenTrade(g_pendDir, g_pendLine, false); }
      else                    g_cTimeoutSkip++;
      g_pendDir = 0;
   }
}

//+------------------------------------------------------------------+
//| Pyramiding on pullback (InpPyramidOnPullback)                    |
//|  Called at each entry-TF close, position open.                   |
//|  phase 0: track the highest (long) / lowest (short) since       |
//|            entry (or last add); a pullback of                    |
//|            InpPyramidPullbackATR x ATR only counts if the        |
//|            trade has already made InpPyramidMinProfitR x R        |
//|  phase 1: add on the 1st candle resuming in the trade            |
//|            direction (close above previous for a long, below     |
//|            for a short), if the trade is still in profit         |
//|            (and SL at entry point if InpPyramidNeedBE)           |
//|                                                                  |
//+------------------------------------------------------------------+
void PyramidOnPullback(const double sl)
{
   MqlRates r[];
   if(CopyRates(_Symbol, InpEntryTF, 1, 1, r) != 1) return;
   double h = r[0].high, l = r[0].low, c = r[0].close, o = r[0].open;

   bool   isLong = (g_grpDir == 1);
   double need   = InpPyramidPullbackATR * g_atrSig;
   if(need <= 0.0) { g_pyrPrevClose = c; return; }

   double progress = isLong ? (g_grpExtreme - g_grpEntry) : (g_grpEntry - g_grpExtreme);
   bool   gateOK   = (progress >= InpPyramidMinProfitR * g_grpRiskDist);

   if(g_pyrPhase == 0)
   {
      bool retr = isLong ? (l <= g_grpExtreme - need) : (h >= g_grpExtreme + need);
      if(retr && gateOK)
         g_pyrPhase = 1;                                   // sufficient pullback: waiting for resumption
      else
      {
         if(isLong) { if(h > g_grpExtreme) g_grpExtreme = h; }
         else       { if(l < g_grpExtreme) g_grpExtreme = l; }
      }
   }
   else
   {
      bool resume = isLong ? (c > o && c > g_pyrPrevClose)
                           : (c < o && c < g_pyrPrevClose);
      if(resume)
      {
         bool inProfit = isLong ? (c > g_grpEntry) : (c < g_grpEntry);
         bool beOK     = true;
         if(InpPyramidNeedBE) beOK = isLong ? (sl >= g_grpEntry) : (sl <= g_grpEntry);

         if(inProfit && beOK)
         {
            if(!OpenTrade(g_grpDir, sl, true)) g_pyrPhase = 0;   // if the order goes through, OpenTrade resets the state
         }
         else
            g_pyrPhase = 0;                                      // conditions not met: resume tracking
      }
   }
   g_pyrPrevClose = c;
}

//+------------------------------------------------------------------+
//| Pyramiding: add at each +k x R step                              |
//+------------------------------------------------------------------+
void CheckPyramid()
{
   if(!InpUsePyramid || g_grpDir == 0 || g_grpAdds >= InpPyramidMax) return;
   if(g_grpRiskDist <= 0.0) return;

   ulong  tk = 0; int d = 0; double sl = 0.0, tp = 0.0;
   if(CountPositions(tk, d, sl, tp) == 0) { g_grpDir = 0; return; }
   if(d != g_grpDir || sl == 0.0) return;

   if(InpPyramidOnPullback) { PyramidOnPullback(sl); return; }   // add on pullback, not on R steps

   if(InpPyramidNeedBE)
   {
      if(g_grpDir == 1  && sl < g_grpEntry) return;     // not yet at entry point
      if(g_grpDir == -1 && sl > g_grpEntry) return;
   }

   MqlRates r[];
   if(CopyRates(_Symbol, InpEntryTF, 1, 1, r) != 1) return;

   double trigger = g_grpEntry + g_grpDir * (g_grpAdds + 1) * InpPyramidStepR * g_grpRiskDist;
   bool   hit     = (g_grpDir == 1) ? (r[0].close >= trigger) : (r[0].close <= trigger);
   if(!hit) return;

   OpenTrade(g_grpDir, sl, true);                       // add SL = current SL (ST line)
}

//+------------------------------------------------------------------+
void OnNewEntryBar()
{
   HandlePending();
   CheckPyramid();
}

//+------------------------------------------------------------------+
void OnTick()
{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq > g_peakEq) g_peakEq = eq;

   datetime tS = iTime(_Symbol, InpSignalTF, 0);
   if(tS != 0 && tS != g_lastSigBar)
   {
      g_lastSigBar = tS;
      OnNewSignalBar();
   }

   if(g_pendDir != 0 || InpUsePyramid)
   {
      datetime tE = iTime(_Symbol, InpEntryTF, 0);
      if(tE != 0 && tE != g_lastEntryBar)
      {
         g_lastEntryBar = tE;
         OnNewEntryBar();
      }
   }
}

//+------------------------------------------------------------------+
//| Optimisation criterion: net profit / max equity drawdown         |
//|  - fewer than InpOptMinTrades trades: rejected (negative score)  |
//|  - PF < InpOptMinPF: score halved                                |
//|  In the tester: Optimisation criterion = "Custom max"            |
//+------------------------------------------------------------------+
double OnTester()
{
   double trades = TesterStatistics(STAT_TRADES);
   double profit = TesterStatistics(STAT_PROFIT);
   double dd     = TesterStatistics(STAT_EQUITY_DD);
   double pf     = TesterStatistics(STAT_PROFIT_FACTOR);

   if(InpOptMinTrades > 0 && trades < InpOptMinTrades)
      return -1.0 + trades / InpOptMinTrades;

   if(dd <= 0.0) dd = 1.0;
   double score = profit / dd;

   if(profit > 0.0 && pf < InpOptMinPF)
      score *= 0.5;

   return score;
}
//+------------------------------------------------------------------+
