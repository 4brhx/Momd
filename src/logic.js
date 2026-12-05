
class Component extends DCLogic {
  // ---------- request form (no date/time: the visitor writes their details, we send them to Telegram) ----------
  EMPTY = { name: '', phone: '', tg: '', biz: '', field: '', details: '', website: '', services: [], budget: '', timeline: '', contact: 'call' };
  state = { w: typeof window !== 'undefined' ? window.innerWidth : 1280, menu: false, ...this.EMPTY, services: [], sending: false, sent: null, err: '', errField: '' };
  SERVICES = [
    ['web', 'موقع إلكتروني'], ['shop', 'متجر إلكتروني'], ['menu', 'قائمة طعام QR Menu'], ['systems', 'لوحة تحكم / نظام إدارة'],
    ['uiux', 'تصميم UI/UX فقط'], ['redesign', 'تطوير موقع قائم'], ['unsure', 'لست متأكدًا بعد'],
  ];
  BUDGETS = ['أقل من ٥٠٠ ألف د.ع', '٥٠٠ ألف – ١٫٥ مليون د.ع', '١٫٥ – ٣ مليون د.ع', 'أكثر من ٣ مليون د.ع', 'غير محددة بعد'];
  TIMELINES = ['بأسرع وقت', 'خلال شهر', 'خلال ١–٣ أشهر', 'غير مستعجل'];
  CONTACTS = [['call', 'اتصال هاتفي'], ['telegram', 'رسالة تيليجرام']];
  FX = {
    up: [{ opacity: 0, transform: 'translateY(44px)' }, { opacity: 1, transform: 'none' }],
    line: [{ transform: 'translateY(165%)' }, { transform: 'none' }],
    fade: [{ opacity: 0 }, { opacity: 1 }],
    pop: [{ opacity: 0, transform: 'scale(0)' }, { opacity: 1, transform: 'scale(1.15)', offset: 0.7 }, { opacity: 1, transform: 'scale(1)' }],
    inflate: [{ transform: 'scale(.62,0)' }, { transform: 'scale(1.02,1.07)', offset: 0.65 }, { transform: 'scale(1)' }],
    clip: [{ clipPath: 'inset(0 0 0 100%)' }, { clipPath: 'inset(0 0 0 0)' }],
  };
  DUR = { up: 900, line: 1100, fade: 700, pop: 650, inflate: 1100, clip: 1500, draw: 1000 };
  EASE = { up: 'cubic-bezier(.2,.7,.1,1)', line: 'cubic-bezier(.7,0,.15,1)', fade: 'ease-out', pop: 'cubic-bezier(.3,.7,.4,1)', inflate: 'cubic-bezier(.3,.7,.3,1)', clip: 'cubic-bezier(.65,0,.25,1)', draw: 'cubic-bezier(.45,0,.2,1)' };
  D = this.build();

  q(s) { return document.querySelector(s); }
  qa(s, r) { return Array.from((r || document).querySelectorAll(s)); }
  rng(seed) { let s = seed; return () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }; }

  star(cx, cy, R) {
    const p = [];
    for (let k = 0; k < 16; k++) {
      const a = (-90 + k * 22.5) * Math.PI / 180, r = k % 2 ? R * 0.7654 : R;
      p.push((cx + r * Math.cos(a)).toFixed(1) + ',' + (cy + r * Math.sin(a)).toFixed(1));
    }
    return 'M' + p.join('L') + 'Z';
  }

  decor(e, sprays, arcs, seed) {
    const r = this.rng(seed), p = e.p || 1;
    const f = v => Math.sign(v) * Math.pow(Math.abs(v), p);
    const pt = (deg, k) => { const t = deg * Math.PI / 180; return [e.cx + (e.rx + k) * f(Math.cos(t)), e.cy - (e.ry + k) * f(Math.sin(t))]; };
    const dots = [];
    sprays.forEach(([a0, a1, n, off, spread, maxR]) => {
      for (let i = 0; i < n; i++) {
        const u = r();
        const [x, y] = pt(a0 + (a1 - a0) * r(), off + spread * u * u);
        dots.push({ x: x.toFixed(1), y: y.toFixed(1), r: (0.5 + maxR * Math.pow(r(), 3) * (1 - u * 0.6)).toFixed(2) });
      }
    });
    let arc = '';
    arcs.forEach(([b0, b1, off, jit]) => {
      const n = Math.max(10, Math.round((b1 - b0) / 2.2)), pts = [];
      for (let i = 0; i <= n; i++) { const [x, y] = pt(b0 + (b1 - b0) * i / n, off + (r() - 0.5) * jit); pts.push(x.toFixed(1) + ',' + y.toFixed(1)); }
      arc += 'M' + pts.join('L');
    });
    return { dots, arc };
  }

  build() {
    const E = { cx: 200, cy: 210, rx: 148, ry: 150, p: 1 };
    const sp = (a0, a1) => [a0, a1, 95, 4, 34, 2.6];
    return {
      hero: this.decor({ cx: 1600, cy: 420, rx: 336, ry: 312, p: 0.667 }, [[4, 48, 190, 8, 100, 4.6]], [[150, 170, 24, 3.2]], 7),
      t1: this.decor(E, [sp(145, 176)], [[25, 70, 10, 1.6]], 11),
      t2: this.decor(E, [sp(18, 62)], [[145, 172, 10, 1.6]], 23),
      t3: this.decor(E, [sp(8, 40)], [[148, 174, 10, 1.6]], 41),
      big: this.decor({ cx: 320, cy: 320, rx: 262, ry: 262, p: 1 }, [[-40, 40, 170, 8, 80, 3.4]], [[-14, 78, 20, 3]], 5),
      heroStar: this.star(1510, 273, 34), lensStar: this.star(150, 118, 26), badgeStar: this.star(200, 150, 100),
      bigStar: this.star(320, 320, 250), iconStar: this.star(32, 58.5, 8), barStar: this.star(80, 20, 10),
      clockDots: [...Array(12)].map((_, i) => { const a = i * Math.PI / 6; return { x: (208 + 58 * Math.sin(a)).toFixed(1), y: (170 - 58 * Math.cos(a)).toFixed(1) }; }),
    };
  }

  // ---------- motion engine ----------
  drawKF(el) {
    let L = 600; try { L = Math.ceil(el.getTotalLength()) + 4; } catch (e) {}
    const d = L + 'px ' + L + 'px';
    return [{ strokeDasharray: d, strokeDashoffset: L + 'px' }, { strokeDasharray: d, strokeDashoffset: '0px' }];
  }
  prep(el) {
    const kind = el.getAttribute('data-fx');
    const kf = kind === 'draw' ? this.drawKF(el) : this.FX[kind];
    if (!kf || !el.animate) return;
    const a = el.animate(kf, { duration: +el.getAttribute('data-dur') || this.DUR[kind], delay: +el.getAttribute('data-at') || 0, easing: this.EASE[kind], fill: 'both' });
    a.pause(); a.currentTime = 0;
    a.onfinish = () => a.cancel();
    el._fx = a;
  }
  play(root) { this.qa('[data-fx]', root).forEach(el => { if (el._fx && el._fx.playState === 'paused') el._fx.play(); }); }
  replay(root) {
    if (this.reduced || !root) return;
    this.qa('[data-fx="draw"]', root).forEach((el, i) => {
      if (el._fx && el._fx.playState !== 'idle') return;
      el.animate(this.drawKF(el), { duration: 850, delay: i * 50, easing: this.EASE.draw, fill: 'backwards' });
    });
  }

  componentDidMount() {
    this.reduced = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    this.onResize = () => {
      const w = window.innerWidth;
      this.setState(w >= 1180 && this.state.menu ? { w, menu: false } : { w });
      clearTimeout(this.rz); this.rz = setTimeout(() => this.buildMarquee(), 250);
    };
    this.onKey = e => { if (e.key === 'Escape' && this.state.menu) this.setState({ menu: false }); };
    window.addEventListener('keydown', this.onKey);
    window.addEventListener('resize', this.onResize);
    if (!this.reduced) this.qa('[data-fx]').forEach(el => this.prep(el));
    this.io = new IntersectionObserver(ents => ents.forEach(en => { if (en.isIntersecting) { this.play(en.target); this.io.unobserve(en.target); } }), { threshold: 0.15, rootMargin: '0px 0px -6% 0px' });
    this.qa('[data-group]').forEach(g => this.io.observe(g));
    this.onScroll = () => { if (!this.raf) this.raf = requestAnimationFrame(() => this.tick()); };
    window.addEventListener('scroll', this.onScroll, { passive: true });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => this.buildMarquee()); else this.buildMarquee();
    this.tick();
    this.initPointer();
    this.initGrain();
    this.startBoil();
    this.slotTimer = setInterval(() => this.slotNext(), 2300);
    this.runIntro();
    this.initBadge();
  }

  componentDidUpdate(prevProps, prevState) {
    const st = this.state;
    if (!prevState.sent && st.sent) setTimeout(() => {
      const card = this.q('[data-request-card]');
      if (card && card.getBoundingClientRect().top < 70) card.scrollIntoView({ behavior: this.reduced ? 'auto' : 'smooth', block: 'start' });
      const sp = this.q('[data-stamp]');
      if (sp && sp.animate && !this.reduced) sp.animate([{ opacity: 0, transform: 'scale(2.4) rotate(-40deg)' }, { opacity: 1, transform: 'scale(.92) rotate(-12deg)', offset: 0.65 }, { opacity: 1, transform: 'scale(1) rotate(-12deg)' }], { duration: 650, delay: 150, easing: 'cubic-bezier(.3,.7,.4,1)', fill: 'backwards' });
    }, 30);
    if (st.errField && st.errField !== prevState.errField) {
      const f = this.q('[data-field][data-name="' + st.errField + '"]');
      if (f) { try { f.focus({ preventScroll: true }); } catch (e) {} const r = f.getBoundingClientRect(); if (r.top < 90 || r.bottom > window.innerHeight) f.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
    }
    if (prevProps.boil !== this.props.boil) this.startBoil();
    if (prevProps.grain !== this.props.grain) this.initGrain();
    if (prevProps.cursor !== this.props.cursor) this.applyCursor();
    if (prevProps.intro !== this.props.intro && (this.props.intro ?? true)) this.runIntro();
    if ((prevState.w >= 860) !== (this.state.w >= 860)) setTimeout(() => this.initBadge(), 0);
    if (prevState.menu !== this.state.menu) {
      document.documentElement.style.overflow = this.state.menu ? 'hidden' : '';
      if (this.state.menu && !this.reduced) this.qa('[data-menu-link]').forEach((l, i) => l.animate(this.FX.line, { duration: 800, delay: 60 + i * 70, easing: this.EASE.line, fill: 'backwards' }));
    }
  }

  componentWillUnmount() {
    window.removeEventListener('resize', this.onResize);
    window.removeEventListener('scroll', this.onScroll);
    window.removeEventListener('mousemove', this.onMove);
    window.removeEventListener('keydown', this.onKey);
    clearInterval(this.timer); clearInterval(this.slotTimer);
    cancelAnimationFrame(this.loopRaf); cancelAnimationFrame(this.raf); cancelAnimationFrame(this.decRaf);
    if (this.io) this.io.disconnect();
    if (this.badgeA) this.badgeA.cancel();
    (this.marq || []).forEach(a => a.cancel());
    document.documentElement.style.overflow = '';
  }

  runIntro() {
    const ov = this.q('[data-intro]');
    if (!ov || this.reduced || !(this.props.intro ?? true)) { this.heroIn(120); return; }
    const bub = ov.querySelector('[data-intro-bubble]'), word = ov.querySelector('[data-intro-word]');
    ov.style.background = '#fff'; ov.style.opacity = '1'; ov.style.display = 'flex';
    document.documentElement.style.overflow = 'hidden';
    bub.animate([{ transform: 'scale(0)' }, { transform: 'scale(1.08)', offset: 0.7 }, { transform: 'scale(1)' }], { duration: 600, easing: 'cubic-bezier(.3,.7,.4,1)', fill: 'both' });
    word.animate([{ clipPath: 'inset(0 0 0 100%)', opacity: 1 }, { clipPath: 'inset(0 0 0 0)', opacity: 1 }], { duration: 950, delay: 380, easing: 'cubic-bezier(.6,0,.3,1)', fill: 'both' });
    setTimeout(() => {
      word.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 250, fill: 'forwards' });
      bub.animate([{ transform: 'scale(1)' }, { transform: 'scale(10)' }], { duration: 750, easing: 'cubic-bezier(.7,0,.2,1)', fill: 'forwards' });
    }, 1600);
    setTimeout(() => {
      ov.style.background = '#D91D26';
      this.heroIn(0);
      const a = ov.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 550, easing: 'ease-out', fill: 'forwards' });
      a.onfinish = () => { ov.style.display = 'none'; ov.getAnimations({ subtree: true }).forEach(x => x.cancel()); if (!this.state.menu) document.documentElement.style.overflow = ''; };
    }, 2300);
  }
  initBadge() {
    if (this.badgeA) { this.badgeA.cancel(); this.badgeA = null; }
    const b = this.q('[data-badge]'); if (!b) return;
    const fit = () => { const t = b.querySelector('text'); if (!t || !t.getComputedTextLength) return; const L = t.getComputedTextLength(); if (L > 0) t.setAttribute('font-size', (parseFloat(t.getAttribute('font-size')) * 520 / L).toFixed(2)); };
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit); else fit();
    if (!this.reduced && b.animate) this.badgeA = b.animate([{ transform: 'rotate(0deg)' }, { transform: 'rotate(-360deg)' }], { duration: 30000, iterations: Infinity });
  }
  heroIn(delay) { setTimeout(() => { const h = this.q('[data-hero]'); if (h) this.play(h); }, delay); }

  buildMarquee() {
    (this.marq || []).forEach(a => a.cancel()); this.marq = [];
    if (this.reduced) return;
    this.qa('[data-marquee]').forEach(tr => {
      const w = tr.scrollWidth / 2; if (!w) return;
      const kf = [{ transform: 'translateX(0px)' }, { transform: 'translateX(' + w + 'px)' }];
      this.marq.push(tr.animate(tr.getAttribute('data-marquee') === '1' ? kf : kf.slice().reverse(), { duration: w / 55 * 1000, iterations: Infinity }));
    });
  }

  tick() {
    this.raf = null;
    const y = window.scrollY, dy = y - (this.lastY ?? y), vh = window.innerHeight;
    this.lastY = y;
    const h = this.q('[data-header]');
    if (h) {
      h.style.borderBottomColor = y > 8 ? '#F5D3CF' : 'transparent';
      if (y < 240 || dy < -3) h.style.transform = 'translateY(0)';
      else if (dy > 3 && !this.state.menu) h.style.transform = 'translateY(-100%)';
    }
    this.qa('[data-parallax]').forEach(el => {
      if (y > vh * 1.6) return;
      el.style.transform = 'translate3d(0,' + (y * +el.getAttribute('data-parallax')).toFixed(1) + 'px,0)';
      el.style.opacity = String(Math.max(0, 1 - y / (vh * 0.85)).toFixed(3));
    });
    const ps = this.q('[data-progress]');
    if (ps) {
      const r = ps.getBoundingClientRect();
      const p = Math.min(1, Math.max(0, (vh * 0.75 - r.top) / (r.height + vh * 0.15)));
      const fill = ps.querySelector('[data-progress-fill]'); if (fill) fill.style.transform = 'scaleX(' + p.toFixed(3) + ')';
      const dots = this.qa('[data-step-dot]', ps);
      dots.forEach((d, i) => { const on = p > i / dots.length + 0.01; d.style.background = on ? '#D91D26' : '#fff'; d.style.borderColor = on ? '#D91D26' : '#0B0707'; });
    }
    this.qa('[data-reveal]').forEach(el => {
      const r = el.getBoundingClientRect(); if (r.bottom < -vh || r.top > vh * 2) return;
      const ws = this.qa('[data-w]', el), n = ws.length;
      const p = this.reduced ? 1 : Math.min(1, Math.max(0, (vh * 0.85 - r.top) / (r.height + vh * 0.3)));
      ws.forEach((w, i) => { const k = Math.min(1, Math.max(0, p * (n + 4) - i)); w.style.opacity = (0.16 + 0.84 * k).toFixed(3); });
    });
    if (this.marq && this.marq.length) { this.vel = Math.min(5, Math.max(this.vel || 0, Math.abs(dy) / 9)); this.decay(); }
  }
  decay() {
    if (this.decRaf) return;
    const step = () => {
      this.vel *= 0.93; if (this.vel < 0.02) this.vel = 0;
      this.marq.forEach(a => { a.playbackRate = 1 + this.vel; });
      this.decRaf = this.vel > 0 ? requestAnimationFrame(step) : null;
    };
    this.decRaf = requestAnimationFrame(step);
  }

  slotNext() {
    const el = this.q('[data-slot]'); if (!el || this.reduced || !el.animate) return;
    const n = el.children.length - 1, i = (this.slotI || 0) + 1;
    if (this.slotA) this.slotA.cancel();
    this.slotA = el.animate([{ transform: 'translateY(' + (-(i - 1) * 1.3) + 'em)' }, { transform: 'translateY(' + (-i * 1.3) + 'em)' }], { duration: 750, easing: 'cubic-bezier(.65,0,.2,1)', fill: 'forwards' });
    this.slotI = i;
    if (i >= n) this.slotA.onfinish = () => { if (this.slotA) this.slotA.cancel(); this.slotA = null; this.slotI = 0; };
  }

  initPointer() {
    const c = this.q('[data-cursor]'), dot = this.q('[data-cursor-dot]'), eye = this.q('[data-cursor-eye]');
    this.fine = !!(window.matchMedia && window.matchMedia('(pointer: fine)').matches);
    let tx = null, ty = null, x = 0, y = 0, hov = false, hid = false;
    this.pupil = { x: 0, y: 0 };
    this.onMove = e => {
      if (tx === null) { x = e.clientX; y = e.clientY; }
      tx = e.clientX; ty = e.clientY;
      const t = e.target && e.target.closest ? e.target : null;
      const isIn = !!(t && t.closest('input,textarea'));
      const isHot = !isIn && !!(t && t.closest('a,button,[data-hover]'));
      if (dot && (isHot !== hov || isIn !== hid)) {
        hov = isHot; hid = isIn;
        dot.style.width = dot.style.height = hov ? '64px' : '14px';
        dot.style.background = hov ? 'transparent' : '#D91D26';
        dot.style.borderWidth = hov ? '0px' : '2px';
        dot.style.opacity = hid ? '0' : '1';
        if (eye) eye.style.opacity = hov ? '1' : '0';
      }
    };
    window.addEventListener('mousemove', this.onMove, { passive: true });
    const loop = () => {
      if (tx !== null) {
        x += (tx - x) * 0.22; y += (ty - y) * 0.22;
        if (c && this.cursorOn) c.style.transform = 'translate3d(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px,0)';
        const svg = this.q('[data-eye]');
        if (svg) {
          const r = svg.getBoundingClientRect();
          if (r.bottom > 0 && r.top < window.innerHeight) {
            const s = r.width / 640, cx = r.left + 320 * s, cy = r.top + 320 * s;
            const dx = tx - cx, dy = ty - cy, d = Math.hypot(dx, dy) || 1, k = Math.min(1, d / (300 * s + 240)) * 130;
            const gx = 320 + dx / d * k - 395, gy = 320 + dy / d * k - 245, P = this.pupil;
            P.x += (gx - P.x) * 0.12; P.y += (gy - P.y) * 0.12;
            const pu = svg.querySelector('[data-pupil]'); if (pu) pu.setAttribute('transform', 'translate(' + P.x.toFixed(1) + ',' + P.y.toFixed(1) + ')');
          }
        }
      }
      this.loopRaf = requestAnimationFrame(loop);
    };
    this.loopRaf = requestAnimationFrame(loop);
    this.applyCursor();
    if (!this.fine || this.reduced) return;
    this.qa('[data-magnet]').forEach(b => {
      b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect(); b.style.transform = 'translate(' + ((e.clientX - r.left - r.width / 2) * 0.25).toFixed(1) + 'px,' + ((e.clientY - r.top - r.height / 2) * 0.35).toFixed(1) + 'px)'; });
      b.addEventListener('mouseleave', () => { b.style.transform = ''; });
    });
    this.qa('[data-tilt]').forEach(t => {
      t.addEventListener('mousemove', e => { const r = t.getBoundingClientRect(), px = (e.clientX - r.left) / r.width - 0.5, py = (e.clientY - r.top) / r.height - 0.5; t.style.transform = 'perspective(900px) rotateY(' + (px * 9).toFixed(2) + 'deg) rotateX(' + (-py * 9).toFixed(2) + 'deg) translateY(-6px)'; });
      t.addEventListener('mouseleave', () => { t.style.transform = ''; });
      t.addEventListener('mouseenter', () => this.replay(t));
    });
  }
  applyCursor() {
    const c = this.q('[data-cursor]');
    this.cursorOn = !!(this.fine && (this.props.cursor ?? true) && !this.reduced);
    if (c) c.style.display = this.cursorOn ? 'block' : 'none';
  }

  initGrain() {
    const g = this.q('[data-grain]'); if (!g) return;
    const on = this.props.grain ?? true;
    if (on && !g.style.backgroundImage) {
      const cv = document.createElement('canvas'); cv.width = cv.height = 180;
      const ctx = cv.getContext('2d'), im = ctx.createImageData(180, 180);
      for (let i = 0; i < im.data.length; i += 4) { const v = Math.random() * 255 | 0; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 46; }
      ctx.putImageData(im, 0, 0);
      g.style.backgroundImage = 'url(' + cv.toDataURL() + ')';
    }
    g.style.display = on ? 'block' : 'none';
  }

  // brand motion: lines "boil", redrawn 12x per second
  startBoil() {
    clearInterval(this.timer);
    if (!(this.props.boil ?? true) || this.reduced) return;
    let i = 0;
    this.timer = setInterval(() => {
      i = (i + 1) % 3;
      document.querySelectorAll('[data-boil]').forEach(el => { if (!window.__kdVis || window.__kdVis(el)) el.setAttribute('seed', String(Number(el.getAttribute('data-boil')) + i * 7)); });
    }, 83);
  }

  ar(v) { return String(v).replace(/\d/g, d => '٠١٢٣٤٥٦٧٨٩'[d]); }

  // ---------- request form → Telegram ----------
  cfg() { return window.KADASH_CONFIG || {}; }
  latin(v) { return String(v || '').replace(/[٠-٩]/g, d => d.charCodeAt(0) - 1632).replace(/[۰-۹]/g, d => d.charCodeAt(0) - 1776); }
  cleanPhone(v) { const t = this.latin(v).trim(); return (t.charAt(0) === '+' ? '+' : '') + t.replace(/\D/g, ''); }
  cleanTg(v) { return this.latin(v).trim().replace(/^(https?:\/\/)?(t\.me|telegram\.me)\//i, '').replace(/^@+/, ''); }
  esc(v) { return String(v == null ? '' : v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

  validate() {
    const s = this.state;
    const digits = this.cleanPhone(s.phone).replace(/\D/g, '');
    const tg = this.cleanTg(s.tg);
    if (s.name.trim().length < 2) return ['name', 'اكتب اسمك حتى نعرف بمن نتواصل.'];
    if (!digits) return ['phone', 'اكتب رقم هاتفك لنتواصل معك.'];
    if (digits.length < 10 || digits.length > 15) return ['phone', 'رقم الهاتف غير مكتمل. مثال: 07701234567'];
    if (tg && !/^[A-Za-z][A-Za-z0-9_]{3,31}$/.test(tg)) return ['tg', 'معرّف تيليجرام غير صحيح. اكتبه بالإنجليزية مثل: @kaddash'];
    if (!s.services.length) return ['services', 'اختر خدمة واحدة على الأقل، أو «لست متأكدًا بعد».'];
    if (s.contact === 'telegram' && !tg) return ['tg', 'اخترت التواصل عبر تيليجرام: اكتب معرّفك هناك، أو اختر الاتصال الهاتفي.'];
    return null;
  }

  compose(id) {
    const s = this.state, e = v => this.esc(v);
    const svc = this.SERVICES.filter(([k]) => s.services.includes(k)).map(([, l]) => l).join('، ');
    const contact = (this.CONTACTS.find(([k]) => k === s.contact) || [, ''])[1];
    const tg = this.cleanTg(s.tg);
    let when = '';
    try { when = new Date().toLocaleString('ar-IQ', { timeZone: 'Asia/Baghdad', dateStyle: 'full', timeStyle: 'short' }); } catch (x) { when = new Date().toString(); }
    const L = [
      '🔔 <b>طلب جلسة تعارف جديد · كدش</b>',
      '<b>رقم الطلب:</b> <code>' + id + '</code>',
      '',
      '👤 <b>الاسم:</b> ' + e(s.name.trim()),
      '📞 <b>الهاتف:</b> <code>' + e(this.cleanPhone(s.phone)) + '</code>',
    ];
    if (tg) L.push('✈️ <b>تيليجرام:</b> @' + e(tg));
    L.push('💬 <b>يفضّل التواصل عبر:</b> ' + e(contact));
    L.push('');
    if (s.biz.trim()) L.push('🏢 <b>النشاط / الشركة:</b> ' + e(s.biz.trim()));
    if (s.field.trim()) L.push('🏷 <b>مجال العمل:</b> ' + e(s.field.trim()));
    L.push('🧩 <b>الخدمة المطلوبة:</b> ' + e(svc));
    if (s.budget) L.push('💰 <b>الميزانية التقريبية:</b> ' + e(s.budget));
    if (s.timeline) L.push('⏱ <b>موعد الإطلاق:</b> ' + e(s.timeline));
    if (s.details.trim()) L.push('', '📝 <b>تفاصيل المشروع:</b>', e(s.details.trim().slice(0, 2500)));
    L.push('', '🕒 ' + e(when));
    return L.join('\n');
  }

  async deliver(text) {
    const C = this.cfg();
    const ctl = window.AbortController ? new AbortController() : null;
    const to = setTimeout(() => ctl && ctl.abort(), 15000);
    try {
      if (C.telegramProxyUrl) {
        // text/plain keeps this a "simple" request (no CORS preflight); the worker parses the JSON
        const r = await fetch(C.telegramProxyUrl, { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' }, body: JSON.stringify({ text }), signal: ctl && ctl.signal });
        if (!r.ok) throw new Error('proxy ' + r.status);
        return;
      }
      const token = String(C.telegramBotToken || '').trim(), chat = String(C.telegramChatId || '').trim();
      if (!token || !chat) {
        console.error('[كدش] بوت تيليجرام غير مُعدّ: ضع telegramBotToken و telegramChatId في KADASH_CONFIG (راجع TELEGRAM_SETUP.md).');
        throw new Error('not-configured');
      }
      const body = new URLSearchParams({ chat_id: chat, text, parse_mode: 'HTML', disable_web_page_preview: 'true' });
      const r = await fetch('https://api.telegram.org/bot' + token + '/sendMessage', { method: 'POST', body, signal: ctl && ctl.signal });
      let j = null; try { j = await r.json(); } catch (x) {}
      if (!r.ok || !j || !j.ok) { console.error('[كدش] رفض تيليجرام الرسالة:', j && j.description); throw new Error('telegram ' + r.status); }
    } finally { clearTimeout(to); }
  }

  async submitRequest() {
    const s = this.state;
    if (s.sending) return;
    if (s.website) { this.setState({ sent: { id: '—', name: s.name, phone: s.phone, svc: '', contact: '' } }); return; } // bot trap
    const bad = this.validate();
    if (bad) { this.setState({ errField: bad[0], err: bad[1] }); return; }
    let last = 0; try { last = +localStorage.getItem('kd-sent') || 0; } catch (x) {}
    if (Date.now() - last < 45000) { this.setState({ err: 'أرسلت طلبًا قبل لحظات. انتظر دقيقة قبل إرسال طلب آخر.', errField: '' }); return; }
    const id = 'KD-' + Date.now().toString(36).slice(-5).toUpperCase();
    this.setState({ sending: true, err: '', errField: '' });
    try {
      await this.deliver(this.compose(id));
      try { localStorage.setItem('kd-sent', String(Date.now())); } catch (x) {}
      const svc = this.SERVICES.filter(([k]) => s.services.includes(k)).map(([, l]) => l).join('، ');
      const contact = s.contact === 'telegram' ? 'تيليجرام' : 'اتصال هاتفي';
      this.setState({ sending: false, sent: { id, name: s.name.trim(), phone: this.cleanPhone(s.phone), svc, contact } });
    } catch (x) {
      this.setState({ sending: false, errField: '', err: 'تعذّر إرسال الطلب الآن. تأكد من اتصالك بالإنترنت وحاول مرة أخرى، أو راسلنا مباشرة على تيليجرام.', sendFailed: true });
    }
  }

  renderVals() {
    const s = this.state, C = this.cfg();
    const wide = s.w >= 860, navWide = s.w >= 1180;
    const tgUser = String(C.telegramUsername || '').replace(/^@/, '').trim();
    const ig = String(C.instagram || 'kaddash.iq').replace(/^@/, '').trim();
    const phone = this.cleanPhone(C.phone || '');
    const set = k => v => this.setState({ [k]: v, err: s.errField === k || !s.errField ? '' : s.err, errField: s.errField === k ? '' : s.errField, sendFailed: false });
    const chip = on => ({
      bg: on ? '#D91D26' : '#fff', fg: on ? '#fff' : '#0B0707', bd: on ? '#D91D26' : 'rgba(11,7,7,.2)',
    });
    return {
      ...this.D,
      wide, narrow: !wide, navWide, navNarrow: !navWide, showCta: s.w >= 560 && !navWide, menuOpen: s.menu && !navWide,
      toggleMenu: () => this.setState({ menu: !this.state.menu }),
      closeMenu: () => this.setState({ menu: false }),
      svcEnter: e => this.replay(e.currentTarget),
      year: this.ar(new Date().getFullYear()),
      tgLink: tgUser ? 'https://t.me/' + tgUser : 'https://t.me/',
      tgHandle: '@' + tgUser,
      igLink: 'https://instagram.com/' + ig,
      igHandle: '@' + ig,
      hasPhone: !!phone, telLink: 'tel:' + phone, phoneLabel: phone,

      // form fields
      name: s.name, phone: s.phone, tg: s.tg, biz: s.biz, field: s.field, details: s.details, website: s.website,
      detailsCount: this.ar(s.details.length),
      onField: e => { const t = e.target, v = t.name === 'details' ? t.value.slice(0, 2500) : t.name === 'phone' || t.name === 'tg' ? this.latin(t.value) : t.value; set(t.name)(v); },
      inv: { name: s.errField === 'name', phone: s.errField === 'phone', tg: s.errField === 'tg', services: s.errField === 'services' },
      svcOpts: this.SERVICES.map(([k, label]) => {
        const on = s.services.includes(k);
        return { label, on, ...chip(on), toggle: () => {
          let v = on ? s.services.filter(x => x !== k) : s.services.concat(k);
          if (!on && k === 'unsure') v = ['unsure']; else if (!on) v = v.filter(x => x !== 'unsure');
          set('services')(v);
        } };
      }),
      budgetOpts: this.BUDGETS.map(label => { const on = s.budget === label; return { label, on, ...chip(on), pick: () => set('budget')(on ? '' : label) }; }),
      timeOpts: this.TIMELINES.map(label => { const on = s.timeline === label; return { label, on, ...chip(on), pick: () => set('timeline')(on ? '' : label) }; }),
      contactOpts: this.CONTACTS.map(([k, label]) => { const on = s.contact === k; return { label, on, ...chip(on), pick: () => set('contact')(k) }; }),
      tgRequired: s.contact === 'telegram',
      submit: e => { e.preventDefault(); this.submitRequest(); },
      sending: s.sending, notSending: !s.sending,
      err: s.err, hasErr: !!s.err, sendFailed: !!s.sendFailed,
      sent: !!s.sent, notSent: !s.sent,
      sentId: s.sent ? s.sent.id : '', sentName: s.sent ? s.sent.name : '', sentPhone: s.sent ? s.sent.phone : '',
      sentSvc: s.sent ? s.sent.svc : '', sentContact: s.sent ? s.sent.contact : '',
      reset: () => this.setState({ ...this.EMPTY, services: [], sent: null, err: '', errField: '', sendFailed: false }),
    };
  }
}
