// Tanıtım ve program sayfaları: kaydırınca belirme ve bildiri cümlesinin
// kelime kelime dolması. JS çalışmazsa her şey baştan görünür kalır.
(function () {
  "use strict";
  const kok = document.documentElement;
  const azHareket = window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // -- kaydırınca belirme ---------------------------------------------------
  const belirenler = document.querySelectorAll(".v-belir");
  if ("IntersectionObserver" in window && !azHareket) {
    kok.classList.add("v-js");
    const gozcu = new IntersectionObserver((girdiler) => {
      girdiler.forEach((g) => {
        if (g.isIntersecting) {
          g.target.classList.add("v-gorundu");
          gozcu.unobserve(g.target);
        }
      });
    }, { threshold: 0.15 });
    belirenler.forEach((el) => gozcu.observe(el));
    // Güvenlik: bir şey takılırsa 4 sn sonra hepsi görünür.
    setTimeout(() => belirenler.forEach((el) => el.classList.add("v-gorundu")), 4000);
  }

  // -- kartlarda imleci izleyen hafif ışık (yalnız fare, az hareket değilse) -
  const fare = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  if (fare && !azHareket) {
    document.querySelectorAll(".v-ozellik, .v-son").forEach((el) => {
      el.classList.add("v-isik");
      el.addEventListener("pointermove", (o) => {
        const r = el.getBoundingClientRect();
        el.style.setProperty("--mx", (o.clientX - r.left) + "px");
        el.style.setProperty("--my", (o.clientY - r.top) + "px");
      }, { passive: true });
    });
  }

  // -- bildiri: kelimeler okuma sırasıyla griden beyaza dolar ---------------
  const bildiri = document.querySelector("[data-dolan]");
  let kelimeler = [];

  function bol() {
    if (!bildiri) return;
    const metin = bildiri.textContent.trim();
    bildiri.textContent = "";
    kelimeler = metin.split(/\s+/).map((k, i) => {
      if (i) bildiri.appendChild(document.createTextNode(" "));
      const s = document.createElement("span");
      s.className = "v-kelime";
      s.textContent = k;
      bildiri.appendChild(s);
      return s;
    });
    doldur();
  }

  function doldur() {
    if (!kelimeler.length) return;
    if (azHareket) { kelimeler.forEach((k) => k.classList.add("v-dolu-k")); return; }
    const kutu = bildiri.getBoundingClientRect();
    const yuk = window.innerHeight;
    // Cümle ekranın %85'inden %35'ine çıkarken dolar.
    const ilerleme = Math.min(1, Math.max(0,
      (yuk * 0.85 - kutu.top) / (yuk * 0.5 + kutu.height * 0.5)));
    const sinir = Math.round(ilerleme * kelimeler.length);
    kelimeler.forEach((k, i) => k.classList.toggle("v-dolu-k", i < sinir));
  }

  if (bildiri) {
    let bekliyor = false;
    window.addEventListener("scroll", () => {
      if (bekliyor) return;
      bekliyor = true;
      requestAnimationFrame(() => { bekliyor = false; doldur(); });
    }, { passive: true });
    window.addEventListener("resize", doldur);
    // ortak.js dil değişince metni yeniden yazar: kelimeleri yeniden böl.
    ORTAK.dilDegisince(bol);
  }
})();
