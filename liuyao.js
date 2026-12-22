// 直接執行「易經卜卦/index.html」裡的排卦與斷卦函式，不另寫一份，兩邊結果永遠一致。
// 用法：node liuyao.js index.html  （從 stdin 讀 {vals, when, cat}，輸出 JSON）
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const a = html.indexOf("const TG='"), b = html.indexOf('const state={');
if (a < 0 || b < 0) { console.error('index.html 的程式結構變了，找不到排卦函式'); process.exit(2); }
const L = new Function(html.slice(a, b) + ';return {build,judge,HEX,XG,TRI,CATS,POS,TG,DZ,WXN};')();
const q = JSON.parse(fs.readFileSync(0, 'utf8'));
if (q.list) { console.log(JSON.stringify({ names: Object.values(L.HEX).map(h => h.full), cats: L.CATS.map(c => [c.id, c.n]) })); process.exit(0); }
const R = L.build(q.vals, q.when, 8, true), J = L.judge(R, q.cat), P = R.P;   // 台灣時間；23:00 換日
const f = p => L.TG[p[0]] + L.DZ[p[1]], nm = (s, z, w) => L.TG[s] + L.DZ[z] + L.WXN[w];
const hu = R.key.slice(1, 4) + R.key.slice(2, 5);
const ylab = r => ['初', '二', '三', '四', '五', '上'][r.i] + '爻';
console.log(JSON.stringify({
  起卦時間: q.when.replace('T', ' '), 四柱: `${f(P.y)}年 ${f(P.m)}月 ${f(P.d)}日 ${f(P.h)}時`, 旬空: L.DZ[P.kong[0]] + L.DZ[P.kong[1]],
  接近交節: P.near ? '起卦時間接近交節，月建可能差一個月' : '',
  本卦: R.H.full, 卦宮: L.TRI[R.pal.pk].n + '宮' + R.pal.label, 卦象: R.ch, 之卦: R.moved ? R.C.full : '六爻安靜，沒有之卦', 之卦卦象: R.moved ? R.cch : '', 互卦: L.HEX[hu].full,
  各爻由上到下: [...R.rows].reverse().map(r => ({
    爻: ylab(r), 六獸: r.shou, 六親: r.q, 納甲: nm(r.s, r.b, r.w), 狀態: r.v === 9 ? '老陽動' : r.v === 6 ? '老陰動' : r.yang ? '少陽' : '少陰',
    世應: r.shi ? '世' : r.ying ? '應' : '', 變爻: r.mov ? r.cq + nm(r.cs, r.cb, r.cw) : '', 伏神: r.fu ? r.fu.q + nm(r.fu.s, r.fu.b, r.fu.w) : '', 旺衰: r.ev.n.map(x => x[0]) })),
  用神: J.u, 程式初判: J.label, 分數: J.tot, 判斷依據: J.N.map(x => x[0]), 應期: J.yq,
  本卦卦辭: R.H.gua, 動爻爻辭: R.rows.filter(r => r.mov).map(r => ylab(r) + '：' + R.H.yao[r.i]), 之卦卦辭: R.moved ? R.C.gua : '',
  卦圖象解: L.XG[R.H.no] || [],
}));
