/**
 * P10.1.4 — preferência "Agrupar abas do mesmo projeto": padrão LIGADO.
 * - Instalação nova (nada gravado): ligado.
 * - Instalação existente: migração ÚNICA para ligado (mesmo que estivesse desligado); depois disso a escolha
 *   do usuário (inclusive desligar) é sempre respeitada. O marcador MIGRATED_KEY impede repetir a migração.
 * Função pura sobre um "storage" (localStorage ou equivalente) para ser testável fora do navegador.
 */
export const KEY = 'group-by-project'
export const MIGRATED_KEY = 'group-by-project-default-on-v1'

export function migrateGroupByProject(st) {
  try {
    if (st.getItem(MIGRATED_KEY) === '1') return
    st.setItem(KEY, '1')
    st.setItem(MIGRATED_KEY, '1')
  } catch { /* modo privado: cai no padrão ligado em readGroupByProject */ }
}

export function readGroupByProject(st) {
  try {
    migrateGroupByProject(st)
    const v = st.getItem(KEY)
    return v === null ? true : v === '1'
  } catch { return true }
}
