const { chromium } = require('playwright');
const { createClient } = require('@supabase/supabase-js');

const SUPABASE_URL = process.env.SUPABASE_URL;
const SUPABASE_KEY = process.env.SUPABASE_KEY;

if (!SUPABASE_URL || !SUPABASE_KEY) {
  console.error('HATA: SUPABASE_URL veya SUPABASE_KEY eksik!');
  process.exit(1);
}

const supabase = createClient(SUPABASE_URL, SUPABASE_KEY);

const EPDK_URL =
  'https://lisans.epdk.gov.tr/epvys-web/faces/pages/lisans/petrolBayilik/pompaFiyatlariOzetSorgula.xhtml';

function normalizeText(str) {
  return (str || '')
    .toLocaleUpperCase('tr-TR')
    .replace(/İ/g, 'I')
    .replace(/Ş/g, 'S')
    .replace(/Ğ/g, 'G')
    .replace(/Ü/g, 'U')
    .replace(/Ö/g, 'O')
    .replace(/Ç/g, 'C')
    .replace(/\s+/g, ' ')
    .trim();
}

function mapBrandKey(rawBrand) {
  const b = normalizeText(rawBrand);
  if (b.includes('OPET')) return 'OPET';
  if (b.includes('SHELL')) return 'SHELL';
  if (b.includes('PETROL OFISI')) return 'PETROL OFISI';
  if (b.includes('BP')) return 'BP';
  if (b.includes('TOTAL')) return 'TOTAL';
  if (b.includes('AYTEMIZ')) return 'AYTEMIZ';
  if (b.includes('TURKIYE PETROLLERI') || b.includes('TP ')) return 'TP';
  if (b.includes('LUKOIL')) return 'LUKOIL';
  if (b.includes('GO ') || b === 'GO' || b.includes('IPRAGAZ')) return 'GO';
  if (b.includes('KADOIL')) return 'KADOIL';
  if (b.includes('SUNPET')) return 'SUNPET';
  if (b.includes('ALPET')) return 'ALPET';
  if (b.includes('MOIL')) return 'MOIL';
  if (b.includes('MILANGAZ')) return 'MILANGAZ';
  if (b.includes('AYGAZ')) return 'AYGAZ';
  return b;
}

function cleanPrice(val) {
  if (!val) return null;
  const cleaned = String(val).replace(',', '.').replace(/[^0-9.]/g, '');
  const num = parseFloat(cleaned);
  if (Number.isNaN(num) || num < 10 || num > 150) return null;
  return num.toFixed(2);
}

async function selectAnyDropdownOption(page, optionKeywords) {
  // 1. Önce gizli/açık standart <select> elemanlarında ara
  const nativeSelected = await page.evaluate((keywords) => {
    const selects = Array.from(document.querySelectorAll('select'));
    for (const sel of selects) {
      const opts = Array.from(sel.options || []);
      for (const opt of opts) {
        const txt = (opt.text || '').toLocaleUpperCase('tr-TR').trim();
        if (keywords.some((k) => txt.includes(k))) {
          sel.value = opt.value;
          sel.dispatchEvent(new Event('change', { bubbles: true }));
          return { ok: true, id: sel.id || sel.name || 'select', text: txt };
        }
      }
    }
    return { ok: false };
  }, optionKeywords);

  if (nativeSelected.ok) {
    await page.waitForTimeout(1500);
    return true;
  }

  // 2. PrimeFaces .ui-selectonemenu bileşenlerini tek tek açıp listeyi kontrol et
  const menuCount = await page.locator('.ui-selectonemenu').count();
  for (let i = 0; i < menuCount; i++) {
    const menu = page.locator('.ui-selectonemenu').nth(i);
    await menu.click({ force: true }).catch(() => {});
    await page.waitForTimeout(700);

    const picked = await page.evaluate((keywords) => {
      const items = Array.from(
        document.querySelectorAll('.ui-selectonemenu-panel li.ui-selectonemenu-item')
      ).filter((el) => el.offsetParent !== null);

      for (const li of items) {
        const txt = (li.innerText || '').toLocaleUpperCase('tr-TR').trim();
        if (keywords.some((k) => txt.includes(k))) {
          li.click();
          return txt;
        }
      }
      return null;
    }, optionKeywords);

    if (picked) {
      await page.waitForTimeout(1500);
      return true;
    }
  }

  return false;
}

async function scrapeEpdkPrices() {
  const browser = await chromium.launch({
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox']
  });

  const context = await browser.newContext({
    locale: 'tr-TR',
    userAgent:
      'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36'
  });

  const page = await context.newPage();
  const collected = [];

  try {
    console.log('EPDK EPVYS sayfası açılıyor...');
    await page.goto(EPDK_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(4000);

    const pageTitle = await page.title();
    const diagInfo = await page.evaluate(() => {
      return {
        url: window.location.href,
        selectCount: document.querySelectorAll('select').length,
        primeMenuCount: document.querySelectorAll('.ui-selectonemenu').length,
        labels: Array.from(document.querySelectorAll('label'))
          .map((l) => l.innerText.trim())
          .filter(Boolean)
          .slice(0, 15),
        bodyPreview: (document.body.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 300)
      };
    });

    console.log('Sayfa Başlığı:', pageTitle);
    console.log('Teşhis Bilgisi:', JSON.stringify(diagInfo));

    const ilOk = await selectAnyDropdownOption(page, ['AFYONKARAHİSAR', 'AFYON']);
    console.log('İl seçimi (AFYONKARAHİSAR):', ilOk);

    const fuelTargets = [
      { key: 'benzin', keywords: ['KURŞUNSUZ BENZİN', 'BENZİN'] },
      { key: 'motorin', keywords: ['MOTORİN'] },
      { key: 'lpg', keywords: ['LPG', 'OTOGAZ'] }
    ];

    for (const fuel of fuelTargets) {
      const fuelSelected = await selectAnyDropdownOption(page, fuel.keywords);
      console.log(`Yakıt seçimi (${fuel.key}):`, fuelSelected);

      const queryClicked = await page.evaluate(() => {
        const buttons = Array.from(document.querySelectorAll('button, input[type="submit"], a.ui-commandlink'));
        for (const btn of buttons) {
          const txt = (btn.innerText || btn.value || '').toLocaleUpperCase('tr-TR');
          if (txt.includes('SORGULA') || txt.includes('ARA') || txt.includes('LİSTELE')) {
            btn.click();
            return true;
          }
        }
        return false;
      });

      if (queryClicked) {
        await page.waitForTimeout(3500);
      }

      const rows = await page.evaluate(() => {
        const tableRows = Array.from(document.querySelectorAll('table tbody tr'));
        return tableRows
          .map((tr) => Array.from(tr.querySelectorAll('td')).map((td) => td.innerText.trim()))
          .filter((cells) => cells.length >= 3);
      });

      console.log(`${fuel.key} için okunan satır sayısı:`, rows.length);

      for (const cells of rows) {
        const joined = cells.join(' | ');
        const priceCell = [...cells].reverse().find((c) => /^\d{2}[.,]\d{2,3}/.test(c.trim()));
        const priceVal = cleanPrice(priceCell);
        if (!priceVal) continue;

        collected.push({
          fuelType: fuel.key,
          cells,
          joined,
          price: priceVal
        });
      }
    }
  } finally {
    await browser.close();
  }

  return collected;
}

async function run() {
  const { data: stations, error } = await supabase.from('gas_stations').select('*');
  if (error || !stations || stations.length === 0) {
    console.error('Supabase istasyon listesi alınamadı:', error);
    process.exit(1);
  }

  console.log(`Veritabanında ${stations.length} istasyon bulundu.`);

  const scraped = await scrapeEpdkPrices();
  if (scraped.length === 0) {
    console.warn('EPDK tablosundan fiyat satırı okunamadı. Mevcut veriler korunuyor.');
    process.exit(0);
  }

  const priceMatrix = {};

  for (const row of scraped) {
    const normJoined = normalizeText(row.joined);
    let matchedDistrict = 'MERKEZ';
    const districts = [
      'BASMAKCI', 'BAYAT', 'BOLVADIN', 'CAY', 'COBANLAR', 'DAZKIRI',
      'DINAR', 'EMIRDAG', 'EVCILER', 'HOCALAR', 'IHSANIYE', 'ISCEHISAR',
      'KIZILOREN', 'SANDIKLI', 'SINANPASA', 'SULTANDAGI', 'SUHUT', 'MERKEZ'
    ];
    for (const d of districts) {
      if (normJoined.includes(d)) {
        matchedDistrict = d;
        break;
      }
    }

    const brandKey = mapBrandKey(row.joined);
    const matrixKey = `${matchedDistrict}__${brandKey}`;
    if (!priceMatrix[matrixKey]) priceMatrix[matrixKey] = {};
    priceMatrix[matrixKey][row.fuelType] = row.price;

    const fallbackKey = `ALL__${brandKey}`;
    if (!priceMatrix[fallbackKey]) priceMatrix[fallbackKey] = {};
    priceMatrix[fallbackKey][row.fuelType] = row.price;
  }

  let updatedCount = 0;

  for (const st of stations) {
    const stDistrict = normalizeText(st.district || 'MERKEZ');
    const stBrand = mapBrandKey(st.brand || st.name || '');

    const exact = priceMatrix[`${stDistrict}__${stBrand}`] || {};
    const fallback = priceMatrix[`ALL__${stBrand}`] || {};

    const newBenzin = exact.benzin || fallback.benzin || st.benzin_price;
    const newMotorin = exact.motorin || fallback.motorin || st.motorin_price;
    const newLpg = exact.lpg || fallback.lpg || st.lpg_price;

    if (
      newBenzin !== st.benzin_price ||
      newMotorin !== st.motorin_price ||
      newLpg !== st.lpg_price
    ) {
      const { error: upErr } = await supabase
        .from('gas_stations')
        .update({
          benzin_price: newBenzin,
          motorin_price: newMotorin,
          lpg_price: newLpg
        })
        .eq('id', st.id);

      if (!upErr) updatedCount++;
    }
  }

  console.log(`Güncelleme tamamlandı. Değişen istasyon sayısı: ${updatedCount}`);
}

run().catch((err) => {
  console.error('Beklenmeyen hata:', err);
  process.exit(1);
});
