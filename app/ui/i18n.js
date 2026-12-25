"use strict";
/* [English, 中文]. The Chinese is written for traders, not translated word by word. */
const STR = {
  week: ["This week", "本周机会"], pairs: ["All pairs", "全部货币对"], journal: ["Journal", "交易记录"], evidence: ["Evidence", "历史回测"],
  refresh: ["Refresh prices", "刷新行情"], scanning: ["Scanning {a} of {b}", "正在扫描 {a}/{b}"],
  updated: ["Updated {a}", "更新时间：{a}"], scanFail: ["Update failed. Showing older prices.", "更新失败，目前显示的是旧行情"],
  missing: ["No prices for {a}", "没有拿到行情：{a}"],
  update: ["Update to {a}", "升级到 {a}"], updating: ["Opening download…", "正在打开下载…"], updFail: ["Update failed", "升级失败"],
  err_offline: ["Yahoo Finance cannot be reached. Check your internet connection.", "连不上 Yahoo 财经，请检查网络。"], err_limited: ["Yahoo Finance is limiting requests. The app tries again in 10 minutes.", "Yahoo 财经暂时限制了访问，程序会在 10 分钟后重试。"],
  first: ["Loading 20 years of weekly prices", "首次启动，正在下载 20 年的周线行情"], firstSub: ["This takes about 20 seconds the first time.", "大约需要 20 秒，以后会快很多。"],

  h_high: ["Check {a} first", "本周先看 {a}"], h_medium: ["No strong setup this week. {a} comes closest.", "本周没有特别好的反转机会，相对较好的是 {a}"],
  h_none: ["No good reversal setup this week", "本周没有像样的反转机会"], and: [" and ", " 和 "], more: [" and {a} more", " 等 {a} 个"],
  hSub: ["In similar setups, price had turned back 4 weeks later {a} of the time. A coin flip is 50%.", "过去出现同样的情况，4 周后价格往回走的占 {a}（抛硬币是 50%）。"],
  theme_buy: ["{a} of these {b} pairs are the same bet: a stronger {c}. Trading several of them multiplies that risk.", "这 {b} 个货币对里，有 {a} 个其实都是在赌{c}走强。同时做几个，等于在同一个方向上加仓。"],
  theme_sell: ["{a} of these {b} pairs are the same bet: a weaker {c}. Trading several of them multiplies that risk.", "这 {b} 个货币对里，有 {a} 个其实都是在赌{c}走弱。同时做几个，等于在同一个方向上加仓。"],
  closed: ["Weekly candles up to {a}. This week's candle closes {b}, your time.", "数据截至{a}收盘的周线。本周 K 线将于{b}收盘（你的当地时间）。"],

  g_high: ["Check first", "优先看"], g_medium: ["Worth a look", "可以留意"], g_low: ["Low chance", "机会不大"], g_streak: ["Streak only", "只有连涨连跌"],
  gRate: ["{a} reversed", "反转率 {a}"], up: ["Up", "看涨"], down: ["Down", "看跌"],
  runUp: ["Up {a} weeks in a row", "连涨 {a} 周"], runDown: ["Down {a} weeks in a row", "连跌 {a} 周"], runUpS: ["Up {a} weeks", "连涨 {a} 周"], runDownS: ["Down {a} weeks", "连跌 {a} 周"], runUp1: ["Up last week", "上周收涨"], runDown1: ["Down last week", "上周收跌"], runFlat: ["Flat last week", "上周基本没动"],
  strength: ["Currency strength", "货币强弱"], strengthSub: ["Blue is strong, orange is weak, against the other majors", "蓝色偏强，橙色偏弱（与其他主要货币相比）"],

  c_high: ["Reversal chance: high", "反转机会：高"], c_medium: ["Reversal chance: medium", "反转机会：中"], c_low: ["Reversal chance: low", "反转机会：低"], c_none: ["No reversal signal", "没有反转信号"],
  turnUp: ["may turn up", "可能止跌回升"], turnDown: ["may turn down", "可能冲高回落"],
  avg: ["20-week average", "20 周均线"], band: ["Within 2 ATR", "均线上下 2 ATR"], o: ["O", "开"], hi: ["H", "高"], lo: ["L", "低"], c: ["C", "收"],
  frame: ["Timeframe", "周期"], f_W: ["W", "周"], f_D: ["D", "日"], f_4H: ["4H", "4小时"], fit: ["Reset view", "重置视图"], big: ["Full width (Esc to leave)", "放大图表（按 Esc 退出）"],
  tv: ["Open this pair in TradingView", "在 TradingView 打开这个货币对"], chartOf: ["{a} price chart", "{a} K 线图"], loading: ["Loading prices…", "正在加载行情…"], noBars: ["No prices for this timeframe.", "没有这个周期的行情。"],
  sup: ["Support", "支撑"], res: ["Resistance", "阻力"],
  pens: ["Drawing tools", "画线工具"], pen_move: ["Select and move", "选择和移动"], pen_line: ["Trend line", "趋势线"], pen_ray: ["Ray", "射线"], pen_level: ["Horizontal line", "水平线"], pen_zone: ["Rectangle", "矩形"], pen_fib: ["Fibonacci retracement", "斐波那契回撤"], pen_ruler: ["Measure", "测量"],
  pen_magnet: ["Magnet: stick to candle highs and lows", "磁铁：自动吸附到 K 线高低点"], pen_trash: ["Delete the selected drawing, or all", "删除选中的画线，没选中则全部删除"], delOne: ["Delete drawing", "删除这条画线"], erased: ["Deleted.", "已删除。"], undo: ["Undo", "撤销"], notSaved: ["Your last change could not be saved.", "刚才的修改没有保存成功。"],
  candle: ["1 candle", "1 根 K 线"], candles: ["{a} candles", "{a} 根 K 线"],
  late: ["Prices for this pair are out of date.", "这个货币对的行情没有更新，请谨慎参考。"], noisy: ["Yahoo's data for this pair has many bad prices.", "这个货币对的数据源错误较多，请以你的平台为准。"],

  why: ["Why this rating", "评级依据"],
  far_above: ["{a} ATR above the 20-week average", "比 20 周均线高出 {a} ATR"], far_below: ["{a} ATR below the 20-week average", "比 20 周均线低了 {a} ATR"],
  farBad: ["Needs 2 or more", "至少要 2 ATR 才算走远"], farTip: ["1 ATR is a normal week's range", "1 ATR 约等于平时一周的波动"], runBad: ["3 weeks in a row or more is stronger", "连续 3 周以上更好"],
  kindCross: ["Cross pair", "交叉盘"], kindCrossTip: ["These have reversed more often", "历史上较容易反转"], kindMajor: ["USD major", "美元直盘"], kindMajorTip: ["Reversals here were close to random", "历史上反转率接近抛硬币"],
  kindExotic: ["Exotic pair", "冷门货币对"], kindExoticTip: ["Betting on reversals here has lost money", "历史上赌反转是亏钱的"],
  past: ["{a} of {b} similar cases reversed", "过去 {b} 次类似情况，反转率 {a}"],

  plan: ["Trade plan", "交易计划"], buy: ["Buy", "做多"], sell: ["Sell", "做空"], entry: ["Entry", "进场"], stop: ["Stop", "止损"], target: ["Target", "止盈"],
  balance: ["Account", "账户资金"], ccy: ["Currency", "账户币种"], risk: ["Risk %", "单笔风险 %"], lots: ["lots", "手"],
  sizeSub: ["Risks {a} to make {b}. Breaks even at a {c} win rate.", "打到止损亏 {a}，打到止盈赚 {b}。按这个盈亏比，长期胜率要超过 {c} 才能赚钱。"], rr: ["Reward to risk", "盈亏比"], pips: ["pips", "点"],
  badPlan: ["Stop and target must be on opposite sides of the entry.", "止损和止盈要分别放在进场价的两边。"], tooSmall: ["Risk is too small for 0.01 lots with this stop.", "按这个止损距离，风险金额连 0.01 手都不够。"], noRate: ["There is no {a} exchange rate right now, so the lots cannot be calculated. Refresh the prices.", "现在没有 {a} 的汇率，算不出手数，请刷新行情再试。"],
  hint: ["Drag the lines on the chart, or right-click a price.", "可以直接拖动图上的线，或在某个价位点右键。"], setTo: ["Set {a} to {b}", "{a}设为 {b}"], note: ["Why this trade?", "为什么做这一单？"], save: ["Save plan", "保存计划"], saved: ["Saved to journal", "已存入交易记录"], reset: ["Reset levels", "恢复默认价位"],

  search: ["Search a pair or currency", "搜索货币，例如 JPY"], all: ["All", "全部"], major: ["USD majors", "美元直盘"], cross: ["Crosses", "交叉盘"], exotic: ["Exotics", "冷门货币"],
  pair: ["Pair", "货币对"], chance: ["Reversal chance", "反转机会"], run: ["Weeks in a row", "连涨 / 连跌周数"], stretch: ["ATR from average", "离均线（ATR）"], price: ["Price", "现价"], noMatch: ["No pair matches.", "没有找到这个货币对。"],
  r_high: ["High", "高"], r_medium: ["Medium", "中"], r_low: ["Low", "低"],
  exoticNote: ["Exotics get no rating, because betting on reversals there has lost money.", "冷门货币不给评级，因为历史上在这些货币上赌反转是亏钱的。"],

  jEmpty: ["No plans yet. Open a pair under This week, set your levels and save the plan. The app then checks daily highs and lows and records whether your stop or target was hit.", "还没有记录。在“本周机会”里点开一个货币对，设好进场、止损和止盈，再点“保存计划”。之后程序会每天对照最高价和最低价，自动记录是打到止损还是止盈。"],
  jClosed: ["Closed trades", "已平仓"], jWin: ["Winners", "胜率"], jAvg: ["Average result", "平均每单"], jSum: ["Total", "总盈亏"], jFew: ["Under 30 closed trades, these numbers are mostly luck.", "平仓不到 30 单，这些数字主要看运气，先别当真。"],
  opened: ["Opened", "开仓日期"], result: ["Result", "结果"], st_open: ["Open", "持仓中"], st_stopped: ["Stopped", "已止损"], st_target: ["Target hit", "已止盈"], st_manual: ["Closed", "手动平仓"],
  closeBtn: ["Close", "平仓"], ok: ["Confirm", "确定"], del: ["Delete", "删除"], delSure: ["Delete?", "确定删除？"],

  eTitle: ["A streak alone means little. Distance from the average matters.", "光看连涨连跌没有用，价格离均线够远才容易反转"], eTitle2: ["What 20 years of prices say", "20 年行情的回测结果"],
  eSub: ["28 USD majors and crosses, weekly candles since {a}. Recalculated on every scan.", "28 个美元直盘和交叉盘，{a} 年至今的周线。每次刷新都会重新计算。"],
  eRate: ["How often each rating reversed", "各评级的历史反转率"], eRateSub: ["Betting on a reversal at the next weekly open, closing 4 weeks later", "下一周开盘时反向进场，持有 4 周后平仓"],
  winr: ["Turned back after 4 weeks", "4 周后往回走"], sample: ["Past cases", "出现次数"], signal: ["Setup", "情况"], net: ["After costs", "扣成本后"], tstat: ["t-value", "t 值"], tnote: ["A t-value above 2 is unlikely to be luck.", "t 值大于 2，才不太可能只是运气。"],
  s_high: ["High", "高"], s_medium: ["Medium", "中"], s_low: ["Low", "低"], s_streak_only: ["3+ week streak, near average", "连续 3 周以上，但离均线不远"], s_streak_exotic: ["Exotics, 3+ week streak", "冷门货币，连续 3 周以上"], s_baseline: ["Ordinary weeks", "普通的一周"],
  eEra: ["The same ratings in different years", "分阶段看，评级是否一直有效"], eEraSub: ["Share that had turned back after 4 weeks", "4 周后往回走的比例"], era: ["Years", "年份"], now: ["now", "至今"],
  eCurve: ["Profit from trading every signal, % of account", "每个信号都做的累计盈亏（占账户 %）"], eCurveSub: ["Held one week, 1% risk per ATR, at most 4% at once, after estimated spread, not compounded", "每单持有一周，每 1 ATR 承担 1% 风险，总风险不超过 4%，已扣估算点差，不计复利"],
  oldRule: ["Any 3+ week streak", "只看连续 3 周以上"], newRule: ["High and medium ratings", "评级为高和中"], sharpe: ["Sharpe ratio", "夏普比率"], dd: ["Worst drawdown", "最大回撤"], yearly: ["Per year", "平均每年"],
  eBuckets: ["The further from the average, the stronger the pull back", "离均线越远，回拉的力度越大"], eBucketsSub: ["Average result after 4 weeks, in ATR, before costs", "反向持有 4 周的平均盈亏（ATR，未扣成本）"],
  eLimits: ["What to be careful about", "使用前请注意"],
  l1: ["The rating rules were chosen after looking at this same history. Expect live results to be weaker.", "评级规则是看过这段历史之后才定下来的，实盘效果很可能会差一些。"],
  l0: ["Ratings do not work in every market. From 2008 to 2013 even the High group was no better than a coin flip.", "评级不是什么行情都有效。2008 到 2013 年，连“高”评级也和抛硬币差不多。"],
  l2: ["Overnight swap is not included. It can cancel the gain on high-yield currencies.", "没有计算隔夜利息。做高息货币时，利息可能会吃掉全部利润。"],
  l3: ["Prices are Yahoo's, not your broker's, and usually a few pips apart. Position sizes leave out spread and overnight swap.", "行情来自 Yahoo，和你的交易平台通常差几个点。手数计算没有包含点差和隔夜利息。"],
  l4: ["This is a shortlist for your own analysis, not advice to trade.", "这份名单只是帮你缩小范围，进不进场还要靠你自己分析，不构成投资建议。"],
};
const CCY = { USD: ["USD", "美元"], EUR: ["EUR", "欧元"], GBP: ["GBP", "英镑"], JPY: ["JPY", "日元"], CHF: ["CHF", "瑞郎"], CAD: ["CAD", "加元"], AUD: ["AUD", "澳元"], NZD: ["NZD", "纽元"] };
let LANG = "en";
const L = pair => pair[LANG === "zh" ? 1 : 0];
const t = (k, v = {}) => L(STR[k]).replace(/\{(\w)\}/g, (_, x) => v[x]);
const ccyName = c => CCY[c] ? L(CCY[c]) : c;
