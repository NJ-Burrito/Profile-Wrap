/* <nj-signature> — Nader Alzghoul's signature, written stroke by stroke. Standalone port of NJ-QA's Settings › About signature
   (NJ-QA hub/js/components/signature.js, 2026-12-01). No dependencies; one file; works under a strict CSP (no inline style attributes needed).
     hover or keyboard focus  = the nine pen strokes are written in order, ~1.9 s;
     click, Enter or Space    = a quick re-write with the underline last and a glow behind it, ~1.1 s;
     at rest                  = the whole signature, still.
   Interruptible: leaving mid-write speeds the rest up and finishes; a click fades what is drawn and starts the flourish.
   prefers-reduced-motion draws nothing (a short opacity dip). Never mirrored in RTL. Ink = currentColor; glow = --nj-sig-glow (default currentColor).
   Usage: load nj-signature.js (script tag, defer), then put an nj-signature element where it belongs; lang="ar" on it or an ancestor gives the Arabic label.
   Paths are generated from nader-signature.svg by build.mjs — edit the SVG, never this list. */
(function () {
  'use strict';
  if (typeof window === 'undefined' || !window.customElements || customElements.get('nj-signature')) return;
  var NS = 'http://www.w3.org/2000/svg', VIEW = '0 0 1354 543';
  var PATHS = [
    "M16 436C32.8 436 47.4 425.5 60.5 415.7C125.1 367.4 168.3 293.4 201.2 221.1C208.9 204.1 215.4 186.6 222.5 169.4C224.4 164.8 225.2 159.7 227.3 155.2C228.8 152 233.4 151.9 234.7 148.8C238.2 140.1 242.2 111.6 244 100.9C244 100.6 244.1 100.4 244.1 100.1C241.5 115.4 237.3 130.7 235.1 146.1C234.7 148.8 237.2 157.5 237 162.8C236.2 181.9 233.4 201.3 233 220.5C232.6 237.3 233.7 254.1 234 270.6C234.1 277.5 233.2 289.3 235.3 295.6C235.8 297.2 238.9 301 239.3 301.6C239 303.4 238.7 305.2 238.4 306.9C239.9 298.7 241.2 301.6 244.4 296.3C246.3 293 247.4 287.6 248.6 284C258.3 255.6 266.6 226.9 278.6 199.4C299.1 152.4 339 63.8 377.8 32.1C383.4 27.6 390.2 20 398.1 20.2C401.7 20.3 403.3 22.3 406 24",
    "M335.6 253.2C333.2 249.6 330.4 241.9 326.3 240.5C314.3 236.2 280.3 286.7 298.7 287C302.3 287 306.2 285.7 308.8 283.2C312.7 279.5 316.9 274.7 321 271.4C323.4 269.5 326.9 269.8 328.7 267C331.2 263.1 332.1 257.2 333.8 252.8C334.4 251.5 335 250.1 335.5 248.8C321.9 281.7 332.5 282.9 359.3 268.4C366 264.8 371.1 236.2 391.4 238C393 238.1 394.9 237.7 396.3 238.6C397.2 239.2 397.4 240.5 398 241C398.9 244.8 399.9 248.7 400.8 252.5C400 248.9 398.2 244.4 398.3 240.8C398.3 239 403.9 230.2 404.9 227.4C405.9 224.4 404.7 222.5 405.2 219.6C405.8 215.8 407.2 211.7 408.3 208.1C414.3 189.2 422.4 169.1 431.2 151.4C433.1 147.6 437.8 146.7 440.2 143.7C445.6 136.9 448.3 125.8 452.2 118C452.5 117.6 452.7 117.2 452.9 116.8C449 124.4 443.6 133 441.3 141.2C440.7 143.3 442.1 145 441.9 147.1C441.5 150 440.5 153.9 439.8 156.8C437.4 165.6 432.9 174.3 429.7 182.9C426.6 191.3 422.5 199.4 418.5 207.5C417.5 209.6 417 212 415.7 213.9C415.2 214.8 412.7 213.9 412.9 214.9C413.1 216.8 413.9 217.5 412.4 219.4C410.4 221.9 407.2 222 405.7 225.2C403.1 230.8 398.9 237.3 397.3 243.2C396.3 246.8 397.9 251.7 396.3 255C395.7 256.3 389.8 257.3 388.4 258.6C384.7 262.2 382.3 267.7 378 270.7C370.2 276 363.4 284.9 360 269.9C359.7 268.7 359.4 267.4 359.1 266.2C364 294.3 379.9 265.7 388.9 258.2C390.8 256.6 394 255.8 396.1 255C398.8 249.9 401.5 244.8 404.2 239.6C402.3 243.7 396.5 251.4 396.6 255.9C397.2 281.6 417 270.9 429.8 262.2C432.3 260.6 431.4 249.9 432.1 246.8C433.9 239.3 438.6 232.5 444.3 227.7C460.6 213.9 461.6 243.2 431.2 257.7C437.4 280.3 455.3 263.8 466.6 255.6C468.6 254.1 473.6 254.3 474.9 252.9C481.9 245.5 485.9 233.4 487.4 223.8C487.5 223.3 487.6 222.8 487.6 222.4C487.1 226 486.7 229.7 486.3 233.2C482.7 237.8 479.1 242.3 475.6 246.9C479.1 242.6 482.4 237.5 486.4 233.7C488.1 232.1 490.8 232 492.8 230.8C496.2 228.7 501.1 220.8 506.2 223.5C509.1 225.1 512 231 514.5 233.5C526.2 245.2 542.1 243.8 557 243",
    "M128 528C127.3 525.1 125.8 521.3 126.1 518.3C129 490.7 164.4 466.9 185.3 452.5C292.6 378.7 451.7 335.6 577.3 303.2C618.5 292.6 660.6 285.3 701.7 274.8C727.1 268.3 753.4 265.2 778.8 258.7C795.2 254.6 812.8 250.5 829.6 249.6C833.5 249.4 836.6 245.1 840.5 244.7C841.9 244.5 842.8 245.8 844.2 245.8C848.8 245.6 853.4 243.9 857.9 243.1C862.8 242.3 867.9 242.7 872.8 241.9C874.5 241.7 875.5 239.9 877.1 239.7C896.9 237.4 917.4 232.3 937 232",
    "M587 285C595.1 272.8 603.3 260.5 611.4 248.4C613.6 245.2 614.5 242.1 615.6 238.4C615.7 237.8 615.3 235.1 615.4 235C619.5 233.1 624.3 230.3 627.1 226.2C629 223.6 629 220.7 630.4 217.9C633.2 212.4 637.1 207 640.5 201.8C664.1 164.6 686.2 126.4 708.1 88.3C711.1 83.2 714.9 83.4 717.6 79.9C719.3 77.8 720.5 74.4 721.8 72C722.3 71 722.8 69.9 723.4 68.9C721.7 72 719 75.4 718.5 78.8C717.9 82.2 720.5 85.9 717.9 91.3C717.6 91.9 715.9 91 715.7 91.7C715.6 92.2 716.8 93.4 716.5 94.4C712.3 109 704 122.8 698.4 136.9C689.7 158.7 681.5 181.5 676.2 204.4C675.6 207.1 676.4 209.8 675.8 212.4C674.1 219.6 672 228.9 675.7 235.9C681.6 247.1 694 231.7 698.6 227.4C701.1 225.1 705.2 225.2 707.4 222.8C710.9 218.9 710 203.4 710.1 198.1",
    "M593 243C597.8 240.8 602.5 238.1 607.6 236.5C610.8 235.4 615.4 236.1 618.3 234.4C621.7 232.5 623.6 227.8 627.5 226.8C629.7 226.2 633.5 227.4 636.2 226.8C646.5 224.8 656.1 218.7 666.4 216.2C668.6 215.7 671.2 216.5 673.4 215.8C675.5 215.1 676.7 212.9 679.2 212.3C686.5 210.3 693.9 208.2 701.3 206.3C704.4 205.5 709.6 207.3 712 204.9C714.1 202.6 713.4 196.3 714.3 193.2C718.7 178 737.2 133.4 748.7 123.7C750.9 121.9 753.1 122.8 755.3 122.6C755.6 122.2 755.9 121.9 756.2 121.5C755.7 145.5 737.9 179.7 721.9 198C717.9 202.6 712.6 200.8 710.3 207.3C708.3 213.1 707.3 230.8 710.9 235.8C713 238.7 715.4 239.4 718 241",
    "M732 214C743.2 211.5 754.2 207.6 765 204",
    "M825 86C844.2 79 877 57.7 896.4 59.8C896.9 59.4 897.3 59 897.8 58.6C896.9 61.4 896.3 65.4 894.7 67.9C891.3 73.3 886 77.3 882 82.1C867.4 99.6 776.2 204.2 783.7 220.7C785.7 225.2 795.5 224.8 799.4 223.5C814.4 218.8 846 212.3 857.7 202.8C858.8 201.9 862.5 184.7 864.2 181.1C868.1 172.9 879.7 155 890.6 163.8C895 167.3 890.2 181 887.3 184.5C885.6 186.5 882.4 186.7 880.3 188.2C871.4 194.6 871.6 201.4 859 203C855.7 203.5 852.5 204 849.2 204.5C853.8 203.8 860 204.1 864.2 202.6C874.2 198.9 876 189.1 887.3 185.8C889.8 182.1 892.3 178.4 894.8 174.7C892.6 178.3 889.7 182 888.1 185.9C886.9 188.5 888.3 192.9 887.9 195.8C887.2 201.2 883.8 205.6 881.1 209.9C880.9 210.2 882.7 211 882.5 212.3C881.1 220.9 879.7 230.4 876.7 238.6C876.2 240.2 874.7 241.2 874.1 242.8C871.7 248.9 871 255.8 868.6 262C863 276.7 836.8 333.5 814.6 319.4C801 310.7 810.8 281.7 817.3 271.1C820.1 266.5 823.7 262.5 826.6 258.1C828.1 255.8 827.9 252.9 829.6 250.7C832.4 247 838.8 247.2 841.4 243.4C843 240.9 843.8 238 845.7 235.5C848.8 231.3 873.4 208 877.4 208.4C878.6 208.5 878.8 209.7 880 210C881 214.2 882 218.4 882.9 222.6C882.5 219.9 879.8 212 880.9 209.7C881.5 208.5 883.5 207.5 884.2 206C885.4 203.7 885.4 200.8 887.3 198.7C888.4 197.6 904.4 192.3 906.9 191.8",
    "M903.9 198C908.6 182.1 919.5 169.7 925.9 154.5C927 152.1 925.5 149.3 926.5 146.7C930.7 135.5 968.5 51.1 973.7 48.6C975.5 47.8 976.8 49.5 978.4 49.6C979.4 48.5 980.3 47.4 981.3 46.3C980.5 49.2 979.9 49.6 979.9 52.6C979.9 55.1 978.4 58.8 977.6 61.3C976.9 63.5 976.4 65.8 975.7 68C974.8 70.5 973.6 73 972.6 75.4C962 100.4 950.7 126 935.3 148.5C930.8 155.2 930.1 151 926.7 153.7C923.7 156.2 907.9 184.8 906.3 189.3C905.8 190.9 905.7 193.7 906.2 195.3C906.8 197.4 908.1 196.1 909.4 196.7C916.1 199.8 924.5 181.7 929.1 177.1C931.4 174.7 934.3 177.4 936 174.9C938.2 171.9 939.3 166.4 940.8 162.9C941.4 161.5 942 160.2 942.5 158.8C940.5 163.4 936.5 169.6 936.6 174.7C936.7 176 937.8 177 937.9 178.4C939 186.9 942.5 191.1 951.4 187.5C956.5 185.4 959.9 181 964.3 178.1C965.7 177.2 975.6 172.3 975.7 172.3C976.7 170.7 976.7 168.3 977.6 166.6C979.8 162.7 982.5 160.8 985.3 157.6C989.1 153.1 988.9 148.9 996 149C998.2 149 999.9 149.5 1001.2 151.3C1010.7 164.8 983 204.4 976.4 181.1C975.1 176.5 975.6 169.6 978.3 165.6C980.1 163 981.2 159.2 984.8 158.4C987.1 157.9 989.4 161.6 991.5 162.4C996.5 164.5 1021 161.6 1024.2 157.6C1027.5 153.5 1029.2 147 1031.6 142.3C1031.8 141.9 1032 141.5 1032.2 141C1025.2 155.1 1021.5 160.4 1023.9 176.5C1025.6 176.3 1026.8 177.2 1028.7 176.3C1032.8 174.5 1035.9 170 1039.1 166.9C1040.8 165.3 1043.5 165.1 1045 163.3C1047 160.6 1047.6 156.1 1049.2 153.1C1049.8 151.9 1050.4 150.7 1051 149.5C1051.2 149 1051.9 147.7 1051.7 148.1C1051.5 148.4 1051.1 149.3 1051.2 149C1051.6 148.3 1051.9 147.6 1052.3 146.9C1049.8 151.9 1046.6 157.1 1045.5 162.7C1044.3 168.5 1047.4 178.8 1054.9 176.7C1065.3 173.8 1069.4 166.7 1081.8 163.5",
    "M1077.7 172.6C1079.6 165.5 1080.9 158.1 1083.2 151.2C1084.7 146.7 1087.2 142.8 1088.6 138.3C1090.1 133.5 1089.5 128.6 1091.4 123.8C1099.8 102.4 1129.6 31.3 1145.3 18.8C1147.4 17.2 1148.8 17.9 1150.9 17.3C1152.3 20.9 1153.4 23 1152.9 27.5C1150.8 49.3 1111.2 113.8 1096.8 132.7C1092.8 138 1089.3 135.4 1085.2 145.5C1081.2 155.3 1080.2 164.4 1081 174.6C1082.3 192.7 1093.9 203.5 1110.9 208.3C1161.8 222.7 1253.1 182 1300.8 161.3C1313.9 155.6 1326.5 148.5 1340 144"
  ];
  var MODES = {
    write:    { total: 1900, gap: 60, min: 90, order: [0, 1, 2, 3, 4, 5, 6, 7, 8], ease: 'cubic-bezier(.45,.05,.3,1)', lastEase: 'cubic-bezier(.45,.05,.3,1)' },
    flourish: { total: 1100, gap: 20, min: 60, order: [0, 1, 3, 4, 5, 6, 7, 8, 2], ease: 'cubic-bezier(.4,0,.2,1)', lastEase: 'cubic-bezier(.12,.7,.2,1)' }
  };
  var GHOST = 0.14, FADE = 120, FINISH_RATE = 3.2;
  var LABEL = { ar: 'توقيع نادر الزغول', en: "Nader Alzghoul's signature" };
  var CSS = 'nj-signature{display:inline-block;inline-size:min(100%,20rem);color:inherit;vertical-align:middle}' +
    'nj-signature .nj-sig{display:block;inline-size:100%;margin:0;padding:.25rem 0;border:0;border-radius:6px;background:none;color:inherit;font:inherit;cursor:pointer;-webkit-tap-highlight-color:transparent}' +
    'nj-signature .nj-sig:focus-visible{outline:2px solid currentColor;outline-offset:4px}' +
    'nj-signature svg{display:block;inline-size:100%;block-size:auto;overflow:visible;fill:none;stroke:currentColor;stroke-width:9.2;stroke-linecap:round;stroke-linejoin:round}' +
    'nj-signature .nj-sig__ghost{opacity:0}' +
    'nj-signature .nj-sig.is-glow svg{animation:nj-sig-glow 640ms ease-out var(--nj-sig-glow-delay,0ms) both}' +
    '@keyframes nj-sig-glow{0%{filter:drop-shadow(0 0 0 transparent)}35%{filter:drop-shadow(0 0 7px var(--nj-sig-glow,currentColor))}100%{filter:drop-shadow(0 0 0 transparent)}}' +
    '@media (prefers-reduced-motion:reduce){nj-signature .nj-sig.is-glow svg{animation:none}}';

  function styleOnce() {
    /* a page whose CSP blocks inline <style> links nj-signature.css instead */
    if (document.getElementById('nj-signature-style') || document.querySelector('link[href*="nj-signature.css"]')) return;
    var s = document.createElement('style'); s.id = 'nj-signature-style'; s.textContent = CSS;
    var nonce = document.querySelector('script[nonce]'); if (nonce && nonce.nonce) s.nonce = nonce.nonce;
    document.head.appendChild(s);
  }
  function el(name, attrs) { var e = document.createElementNS(NS, name); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; }
  function noMotion() { return !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches); }
  /* each stroke's time is proportional to its length, never under the floor */
  function durations(lens, cfg) {
    var n = lens.length, budget = cfg.total - cfg.gap * (n - 1), sum = lens.reduce(function (a, b) { return a + b; }, 0), out = [], floored = 0, rest = 0;
    lens.forEach(function (L) { if (budget * L / sum < cfg.min) floored++; else rest += L; });
    lens.forEach(function (L) { out.push(budget * L / sum < cfg.min ? cfg.min : (budget - floored * cfg.min) * L / rest); });
    return out;
  }

  function build(host) {
    styleOnce();
    var lang = ((host.closest('[lang]') || document.documentElement).getAttribute('lang') || 'en').slice(0, 2).toLowerCase();
    var svg = el('svg', { viewBox: VIEW, 'aria-hidden': 'true', focusable: 'false' });
    var ghost = el('g', { class: 'nj-sig__ghost' }), ink = el('g', { class: 'nj-sig__ink' });
    var paths = PATHS.map(function (d) { var p = el('path', { d: d }); ink.appendChild(p); ghost.appendChild(el('path', { d: d })); return p; });
    svg.appendChild(ghost); svg.appendChild(ink);
    var btn = document.createElement('button');
    btn.type = 'button'; btn.className = 'nj-sig'; btn.setAttribute('data-state', 'rest');
    btn.setAttribute('aria-label', host.getAttribute('label') || LABEL[lang] || LABEL.en);
    btn.appendChild(svg); host.appendChild(btn);

    var state = 'rest', anims = [], aux = [], seq = 0;
    function set(s) { state = s; btn.setAttribute('data-state', s); }
    function clear() { anims.concat(aux).forEach(function (a) { a.cancel(); }); anims = []; aux = []; btn.classList.remove('is-glow'); }
    function finish(token) {
      if (token !== seq) return;
      var fade = ghost.animate([{ opacity: GHOST }, { opacity: 0 }], { duration: 160, easing: 'ease-out', fill: 'forwards' });
      anims.forEach(function (a) { a.cancel(); });   /* the dash's end frame is the still signature: cancelling shows the same pixels */
      anims = []; aux.push(fade); set('rest');
      fade.onfinish = function () { if (token === seq) clear(); };
    }
    function run(mode, token, ghostFrom) {
      if (token !== seq) return;
      clear();
      var cfg = MODES[mode], lens = paths.map(function (p) { return p.getTotalLength(); }), dur = durations(lens, cfg), t = 0, lastStart = 0;
      cfg.order.forEach(function (i, k) {
        var L = lens[i], da = (L + 2) + ' ' + (L + 14), last = k === cfg.order.length - 1;
        if (last) lastStart = t;
        anims.push(paths[i].animate([{ strokeDasharray: da, strokeDashoffset: L + 8 }, { strokeDasharray: da, strokeDashoffset: 0 }],
          { duration: dur[i], delay: t, easing: last ? cfg.lastEase : cfg.ease, fill: 'both' }));
        t += dur[i] + cfg.gap;
      });
      aux.push(ghost.animate([{ opacity: ghostFrom }, { opacity: GHOST }], { duration: 220, easing: 'ease-out', fill: 'forwards' }));
      if (mode === 'flourish') { btn.style.setProperty('--nj-sig-glow-delay', Math.round(lastStart) + 'ms'); btn.classList.add('is-glow'); }
      set(mode);
      anims[anims.length - 1].finished.then(function () { finish(token); }, function () { /* cancelled by a newer play */ });
    }
    function play(mode) {
      var token = ++seq;
      if (noMotion()) { clear(); set('rest'); ink.animate([{ opacity: 1 }, { opacity: 0.55 }, { opacity: 1 }], { duration: 240, easing: 'ease-out' }); return; }
      if (state === 'rest') { run(mode, token, 1); return; }
      var out = ink.animate([{ opacity: 1 }, { opacity: 0 }], { duration: FADE, easing: 'ease-out', fill: 'forwards' });
      out.onfinish = function () { if (token !== seq) { out.cancel(); return; } var g0 = +getComputedStyle(ghost).opacity; clear(); set('rest'); out.cancel(); run(mode, token, g0); };
    }
    function enter() {
      if (state === 'finishing') { anims.forEach(function (a) { a.updatePlaybackRate(1); }); set('write'); }
      else if (state === 'rest') play('write');
    }
    function leave() {
      if (state !== 'write') return;
      anims.forEach(function (a) { a.updatePlaybackRate(FINISH_RATE); });
      set('finishing');
    }
    btn.addEventListener('pointerenter', function (e) { if (e.pointerType !== 'touch') enter(); });
    btn.addEventListener('pointerleave', function (e) { if (e.pointerType !== 'touch') leave(); });
    btn.addEventListener('focus', function () { try { if (btn.matches(':focus-visible')) enter(); } catch (e) { enter(); } });
    btn.addEventListener('blur', leave);
    btn.addEventListener('click', function () { play('flourish'); });
    host.play = play;   /* host.play('write' | 'flourish') for demos */
  }

  customElements.define('nj-signature', class extends HTMLElement {
    connectedCallback() { if (!this.firstElementChild) build(this); }
  });
})();
