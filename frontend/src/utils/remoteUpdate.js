// Órbita P3.3 — regras PURAS da atualização remota (sem React, sem rede): estados, reconexão, PWA, acesso.
// Testado em remoteUpdate.test.mjs (node src/utils/remoteUpdate.test.mjs).

/** Etapas na ordem em que acontecem. `reconnecting` é do lado do celular (o servidor está reiniciando). */
export const STEPS = [
  ['waiting_runs', 'Aguardando término das execuções'],
  ['verifying_signature', 'Verificando assinatura'],
  ['downloading', 'Baixando'],
  ['verifying_integrity', 'Verificando integridade'],
  ['installing', 'Instalando'],
  ['restarting', 'Reiniciando'],
  ['reconnecting', 'Reconectando'],
  ['done', 'Atualização concluída'],
]
export const LABEL = {
  idle: 'Sem atualização em andamento', checking: 'Buscando atualização', available: 'Atualização disponível',
  failed: 'Falha na atualização', ...Object.fromEntries(STEPS),
}
export const ACTIVE = ['waiting_runs', 'verifying_signature', 'downloading', 'verifying_integrity', 'installing', 'restarting']

/** Quanto tempo reconectando antes de desistir e orientar a recuperação (instalador do Windows leva até ~4 min). */
export const RECONNECT_GIVE_UP_MS = 8 * 60 * 1000

/**
 * Estado exibido. `op` = operação do servidor; `offline` = a última consulta falhou.
 * Sucesso SÓ quando o servidor (já reconectado) confirma state=done com a versão do alvo em execução: voltar a
 * conectar, sozinho, nunca é sucesso.
 */
export function viewState(op, { offline = false, since = 0, now = Date.now(), runningVersion = '' } = {}) {
  if (!op) return { state: 'idle', label: LABEL.idle, progress: null, expectedDisconnect: false, gaveUp: false }
  let state = op.state
  const restarting = state === 'restarting' || state === 'installing'
  if (offline && restarting) {
    const gaveUp = since > 0 && now - since > RECONNECT_GIVE_UP_MS
    return { state: gaveUp ? 'failed' : 'reconnecting', label: gaveUp ? LABEL.failed : LABEL.reconnecting, progress: null,
      expectedDisconnect: true, gaveUp }
  }
  if (state === 'done' && op.version && runningVersion && op.version !== runningVersion) state = 'failed'
  const progress = state === 'downloading' && typeof op.progress === 'number' ? Math.max(0, Math.min(1, op.progress)) : null
  return { state, label: LABEL[state] || state, progress, expectedDisconnect: restarting, gaveUp: false }
}

/** Índice da etapa atual em STEPS (para a lista de progresso); -1 se fora do fluxo. */
export function stepIndex(state) { return STEPS.findIndex(([k]) => k === state) }

/** Espera (ms) antes da próxima tentativa de reconexão: 1s, 2s, 3s... até 5s. */
export function reconnectDelay(attempt) { return Math.min(5000, 1000 + 1000 * Math.max(0, attempt)) }

/** O front em cache é de outra versão que o backend? (celular com PWA antiga) */
export function isStaleFrontend(builtVersion, backendVersion) {
  const a = String(builtVersion || ''), b = String(backendVersion || '')
  return !!a && !!b && a !== 'dev' && b !== 'dev' && a !== b
}

/** Como o navegador chegou até o Órbita (só para o usuário identificar a instância). */
export function describeAccess(hostname, isStandalone = false) {
  const h = String(hostname || '').toLowerCase()
  let via = 'Internet / servidor'
  if (h === 'localhost' || h === '127.0.0.1' || h === '::1') via = 'Neste computador'
  else if (/^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\./.test(h) || h.endsWith('.ts.net')) via = 'Tailscale'
  else if (/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(h)) via = 'Rede local'
  return via + (isStandalone ? ' · PWA instalado' : ' · navegador')
}

/** Texto para quando não dá para atualizar daqui. */
export function blockedReason(v) {
  if (!v) return ''
  if (!v.supported) return v.unsupported_reason || 'Atualização indisponível nesta instalação.'
  if (!v.enabled) return 'A atualização remota está desativada neste computador.'
  if (v.device_authorized === false && !v.local) return 'Este dispositivo não está autorizado a atualizar o Órbita. Autorize-o no computador (Configurações → Atualizações → Dispositivos autorizados).'
  if (v.secure_transport === false && !v.local) return 'Conexão sem proteção (HTTP na rede local): por segurança a senha não é enviada. Acesse pelo Tailscale ou por HTTPS.'
  if (v.account_required) return 'Entre com a conta de administrador para atualizar (o acesso só por link/token não basta).'
  return ''
}

/** Frase com o que impede atualizar AGORA ('' = ocioso). Estado desconhecido bloqueia. */
export function activityText(a) {
  if (!a) return 'Não foi possível saber se há execuções ativas.'
  if (!a.known) return 'Não foi possível saber se há execuções ativas — nada será instalado até saber.'
  return a.idle ? '' : (a.reasons || []).join(' · ')
}

export function randomId(bytes = 16) {
  const b = new Uint8Array(bytes)
  ;(globalThis.crypto || { getRandomValues: x => x.map(() => Math.floor(Math.random() * 256)) }).getRandomValues(b)
  return Array.from(b, x => x.toString(16).padStart(2, '0')).join('')
}

/** Apaga os caches da PWA, pede o service worker novo e recarrega: assets e cache passam a ser os da versão nova. */
export async function refreshPwa() {
  try {
    if (globalThis.caches) { for (const k of await caches.keys()) await caches.delete(k) }
    const reg = await navigator.serviceWorker?.getRegistration()
    await reg?.update()
  } catch { /* segue para o reload mesmo assim */ }
  location.reload()
}
