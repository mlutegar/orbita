/** Vibração tátil curta (no-op onde não há suporte, ex.: iOS Safari/desktop). */
export function haptic(ms = 10) {
  try { navigator.vibrate?.(ms) } catch {}
}
