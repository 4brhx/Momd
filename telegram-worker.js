// =====================================================================
//  وسيط اختياري لبوت تيليجرام (Cloudflare Worker)
//  يحفظ توكن البوت على الخادم بدل وضعه داخل الموقع.
//  طريقة الإعداد مشروحة في TELEGRAM_SETUP.md (الخيار الثاني).
//
//  متغيرات البيئة المطلوبة في Cloudflare (Settings → Variables):
//    BOT_TOKEN       توكن البوت من @BotFather   (اجعله Secret)
//    CHAT_ID         رقم المحادثة التي تصلها الطلبات
//    ALLOWED_ORIGIN  اختياري: رابط موقعك، مثل https://kaddash.iq
// =====================================================================
export default {
  async fetch(request, env) {
    const origin = env.ALLOWED_ORIGIN || '*';
    const cors = {
      'Access-Control-Allow-Origin': origin,
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
    };
    if (request.method === 'OPTIONS') return new Response(null, { headers: cors });
    if (request.method !== 'POST') return new Response('Method not allowed', { status: 405, headers: cors });
    if (origin !== '*' && request.headers.get('Origin') !== origin) return new Response('Forbidden', { status: 403, headers: cors });

    let text = '';
    try {
      const body = JSON.parse(await request.text());
      text = String(body.text || '').slice(0, 4000);
    } catch (e) {
      return new Response('Bad request', { status: 400, headers: cors });
    }
    if (!text.trim()) return new Response('Bad request', { status: 400, headers: cors });

    const r = await fetch('https://api.telegram.org/bot' + env.BOT_TOKEN + '/sendMessage', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: env.CHAT_ID, text, parse_mode: 'HTML', disable_web_page_preview: true }),
    });
    return new Response(JSON.stringify({ ok: r.ok }), {
      status: r.ok ? 200 : 502,
      headers: { ...cors, 'Content-Type': 'application/json' },
    });
  },
};
