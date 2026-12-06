// Cache Shredder 1.0.0
//
// По умолчанию (сразу после установки) расширение включено.
//
// Включено: после каждой завершённой загрузки весь кэш браузера удаляется.
// Удаление запускается с задержкой в 1 секунду: серия запросов одной страницы
// даёт одну очистку, а не сотню. Если запросы идут непрерывно, очистка всё равно
// выполняется не реже чем раз в 5 секунд.
// Выключено: слушатели запросов снимаются, браузер работает как обычно.
//
// Запросы не изменяются: для сайтов расширение невидимо.
// Ограничение: Chrome не даёт расширению запретить запись в кэш, поэтому данные
// попадают на диск и удаляются вскоре после загрузки.

const DEBOUNCE_MS = 1000;
const MAX_WAIT_MS = 5000;
const FILTER = { urls: ["*://*/*"] };
const REQUEST_EVENTS = [chrome.webRequest.onCompleted, chrome.webRequest.onErrorOccurred];

// ---------- Состояние ----------
// Хранится в storage: service worker в MV3 выгружается после простоя,
// и переменные при этом теряются.

// Пока пользователь ни разу не выключал расширение, значения в storage нет,
// и это считается «включено».
let enabled = true;
const ready = chrome.storage.local
  .get("enabled")
  .then(({ enabled: saved }) => { enabled = saved !== false; });

// Все изменения состояния выполняются строго по очереди.
let queue = ready.then(applyState).catch(console.error);

// ---------- Слушатели ----------
// Регистрируются синхронно в начале скрипта. Тогда Chrome доставит событие,
// которое разбудило выгруженный воркер (клик или запрос), а не потеряет его.

for (const event of REQUEST_EVENTS) event.addListener(onRequestDone, FILTER);
chrome.action.onClicked.addListener(toggle);
chrome.runtime.onStartup.addListener(() => {
  // Удаляем остатки кэша после прошлой сессии (например, после сбоя).
  queue = queue.then(() => enabled && clearNow()).catch(console.error);
});
chrome.runtime.onInstalled.addListener(({ reason }) => {
  // При первой установке расширение сразу включено: удаляем накопленный кэш,
  // так же как при включении кликом.
  if (reason === "install") queue = queue.then(() => enabled && clearNow()).catch(console.error);
});

function onRequestDone() {
  ready.then(() => { if (enabled) scheduleClear(); });
}

function toggle() {
  queue = queue.then(async () => {
    enabled = !enabled;
    await chrome.storage.local.set({ enabled });
    await applyState();
    // При включении удаляем накопленный кэш, при выключении удаляем
    // записи последней страницы, чтобы они не остались на диске.
    await clearNow();
  }).catch(console.error);
}

async function applyState() {
  // Когда расширение выключено, слушателей нет, и запросы его не будят.
  for (const event of REQUEST_EVENTS) {
    if (enabled && !event.hasListener(onRequestDone)) event.addListener(onRequestDone, FILTER);
    if (!enabled && event.hasListener(onRequestDone)) event.removeListener(onRequestDone);
  }
  if (!enabled) cancelScheduledClear();
  const state = enabled ? "on" : "off";
  await chrome.action.setIcon({ path: { 16: `icon-${state}-16.png`, 32: `icon-${state}-32.png` } });
  await chrome.action.setTitle({ title: enabled ? "Cache Shredder enabled" : "Cache Shredder disabled" });
}

// ---------- Очистка ----------

let timer = null;
let firstRequestAt = 0;

function scheduleClear() {
  const now = Date.now();
  if (timer === null) firstRequestAt = now;
  else clearTimeout(timer);
  const delay = Math.max(0, Math.min(DEBOUNCE_MS, firstRequestAt + MAX_WAIT_MS - now));
  timer = setTimeout(() => { timer = null; clearNow(); }, delay);
}

function cancelScheduledClear() {
  if (timer !== null) { clearTimeout(timer); timer = null; }
}

let running = null;
let again = false;

// Если очистку запросили во время уже идущей, после неё будет ещё одна.
// Так не теряются записи, сделанные во время очистки.
function clearNow() {
  if (running) { again = true; return running; }
  running = (async () => {
    do {
      again = false;
      await chrome.browsingData.removeCache({ since: 0 });
    } while (again);
  })().catch(console.error).finally(() => { running = null; });
  return running;
}
