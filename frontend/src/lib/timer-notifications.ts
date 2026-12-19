/**
 * Timer notifications: the running countdown shown as a card outside the app.
 *
 * A phone put down next to the pan locks itself, and the in-app chip goes with
 * it. Mirroring every timer into a notification puts it back where it can be
 * read — on the lock screen — and turns the ring into something that shows up
 * even when the app is not on screen.
 *
 * A notification has no clock of its own, and reposting it every second to fake
 * one wakes the device up for nothing. The card therefore states when the timer
 * ends ("Prêt à 14:32") and is posted once per state change. The ring is posted
 * by `public/sw-timers.js` from a single timeout, since the page may be frozen
 * by then; the page posts it too when it wakes up. Both write under the same
 * tag per timer, so the second post replaces the first in place.
 */

import { formatClock } from '@/lib/parse-durations';

/** Shared with the service worker: same prefix, same shape. */
const TAG_PREFIX = 'miam-timer-';
const PREF_KEY = 'miam-timer-notifications';
const ICON = '/icon-192x192.png';
/** Flat white glyph: Android draws the badge as a silhouette in the status bar. */
const BADGE = '/badge-timer.png';
const VIBRATION_PATTERN = [500, 250, 500, 250, 500];

/**
 * What a card is allowed to carry. `NotificationOptions` in the DOM types stops
 * at the fields a page can use; buttons and vibration only exist on the service
 * worker side, which is where these cards are posted from.
 */
type CardOptions = NotificationOptions & {
  tag: string;
  actions?: { action: string; title: string }[];
  vibrate?: number[];
};

/** Buttons under the card, in the order Android lays them out. */
const RUNNING_ACTIONS = [
  { action: 'pause', title: 'Pause' },
  { action: 'stop', title: 'Annuler' },
];
const PAUSED_ACTIONS = [
  { action: 'resume', title: 'Reprendre' },
  { action: 'stop', title: 'Annuler' },
];

export interface TimerNotification {
  id: string;
  /** Duration label, e.g. "10 min". */
  label: string;
  /** Wall-clock end, for a running timer. */
  endsAt?: number;
  /** What is left, for a paused timer. */
  remainingMs?: number;
  /** Path to reopen when the notification is tapped. */
  url?: string;
}

/** Notifications need both the API and a service worker to reach a lock screen. */
export function notificationsSupported(): boolean {
  return typeof window !== 'undefined' && 'Notification' in window;
}

export function notificationPermission(): NotificationPermission {
  return notificationsSupported() ? Notification.permission : 'denied';
}

/** Opt-out preference; notifications are on as soon as permission is given. */
export function notificationsAllowed(): boolean {
  try {
    return localStorage.getItem(PREF_KEY) !== 'off';
  } catch {
    return true;
  }
}

export function setNotificationsAllowed(allowed: boolean) {
  try {
    localStorage.setItem(PREF_KEY, allowed ? 'on' : 'off');
  } catch {
    /* storage full or unavailable */
  }
}

/** True when a timer may post a card right now, without asking anything. */
export function notificationsEnabled(): boolean {
  return notificationsSupported() && notificationsAllowed() && Notification.permission === 'granted';
}

/**
 * Asks for permission if it was never answered. Must be called from a user
 * gesture — browsers ignore the prompt otherwise.
 */
export async function requestNotificationPermission(): Promise<NotificationPermission> {
  if (!notificationsSupported()) return 'denied';
  if (Notification.permission !== 'default') return Notification.permission;
  try {
    return await Notification.requestPermission();
  } catch {
    return 'denied';
  }
}

async function registration(): Promise<ServiceWorkerRegistration | undefined> {
  if (!('serviceWorker' in navigator)) return undefined;
  try {
    // `getRegistration` over `ready`: it resolves with `undefined` when there is
    // no worker (dev server, first load) instead of hanging forever.
    return await navigator.serviceWorker.getRegistration();
  } catch {
    return undefined;
  }
}

function tagOf(id: string): string {
  return `${TAG_PREFIX}${id}`;
}

async function show(title: string, options: CardOptions) {
  if (!notificationsEnabled()) return;
  const reg = await registration();
  if (reg) {
    await reg.showNotification(title, options);
    return;
  }
  // Desktop browsers without a worker can still post a plain notification;
  // mobile ones cannot, and simply get nothing. The buttons go with the worker.
  try {
    new Notification(title, options);
  } catch {
    /* constructor unavailable, e.g. Android Chrome */
  }
}

async function close(id: string) {
  const reg = await registration();
  if (!reg) return;
  try {
    const open = await reg.getNotifications({ tag: tagOf(id) });
    for (const notification of open) notification.close();
  } catch {
    /* getNotifications unsupported */
  }
}

/** Wall-clock time as `14:32`, the moment a running timer rings. */
export function formatEndTime(endsAt: number): string {
  const date = new Date(endsAt);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/**
 * Ongoing card for a running timer: which timer it is, when it rings, and the
 * two buttons that spare a trip back into the app. Static — nothing reposts it
 * until the timer changes state.
 *
 * Everything the buttons need travels in `data` — the worker handling the press
 * has no state of its own, and the page that does may be frozen.
 */
export function showRunningNotification(timer: TimerNotification) {
  if (timer.endsAt === undefined) return;
  void show(`Minuteur ${timer.label}`, {
    tag: tagOf(timer.id),
    body: `Prêt à ${formatEndTime(timer.endsAt)}`,
    icon: ICON,
    badge: BADGE,
    silent: true,
    requireInteraction: true,
    actions: RUNNING_ACTIONS,
    data: { url: timer.url, label: timer.label, endsAt: timer.endsAt },
  });
}

export function showPausedNotification(timer: TimerNotification) {
  const remainingMs = timer.remainingMs ?? 0;
  void show(`Minuteur ${timer.label}, en pause`, {
    tag: tagOf(timer.id),
    body: `${formatClock(Math.max(0, remainingMs))} restantes`,
    icon: ICON,
    badge: BADGE,
    silent: true,
    requireInteraction: true,
    actions: PAUSED_ACTIONS,
    data: { url: timer.url, label: timer.label, remainingMs },
  });
}

/**
 * The ring, as a card: it takes the chrono's place, same tag and same layout,
 * so the countdown ends by turning into its own answer. Stays silent when the
 * app is on screen, where the alarm sound and the chip already say it.
 */
export function showDoneNotification(timer: TimerNotification) {
  const inForeground = typeof document !== 'undefined' && document.visibilityState === 'visible';
  void show("C'est prêt !", {
    tag: tagOf(timer.id),
    body: `Minuteur ${timer.label}`,
    icon: ICON,
    badge: BADGE,
    silent: inForeground,
    requireInteraction: true,
    vibrate: inForeground ? undefined : VIBRATION_PATTERN,
    data: { url: timer.url, done: true },
  });
}

export function clearNotification(id: string) {
  void close(id);
}

/**
 * Drops the "done" cards once the app is back on screen: the alert has been
 * seen, and leaving it in the shade turns it into stale noise.
 */
export async function clearDoneNotifications() {
  const reg = await registration();
  if (!reg) return;
  try {
    const open = await reg.getNotifications();
    for (const notification of open) {
      if (notification.tag.startsWith(TAG_PREFIX) && notification.data?.done) notification.close();
    }
  } catch {
    /* getNotifications unsupported */
  }
}

function post(message: unknown) {
  if (!('serviceWorker' in navigator)) return;
  void registration().then((reg) => {
    reg?.active?.postMessage(message);
  });
}

/**
 * Hands the ring over to the service worker, which is not frozen with the page
 * and can post the "done" card on time. Best effort: a worker the browser shut
 * down in the meantime loses its timeout, and the page posts the card itself
 * when it wakes up.
 */
export function scheduleDoneNotification(timer: TimerNotification) {
  if (!notificationsEnabled() || timer.endsAt === undefined) return;
  post({
    type: 'miam-timer-schedule',
    timer: { id: timer.id, label: timer.label, endsAt: timer.endsAt, url: timer.url },
  });
}

export function cancelDoneNotification(id: string) {
  post({ type: 'miam-timer-cancel', id });
}
