/**
 * Fonte única de verdade dos atalhos de teclado.
 * Os handlers ficam em useKeyboardShortcuts.js; os tooltips usam withShortcut().
 * Mantendo tudo aqui, o texto do tooltip nunca diverge do atalho real.
 */
export const SHORTCUTS = {
  togglePlan:    { combo: 'Alt+P',          label: 'Plan mode (ligar/desligar)' },
  nextTab:       { combo: 'Ctrl+Tab',       label: 'Próxima aba' },
  prevTab:       { combo: 'Ctrl+Shift+Tab', label: 'Aba anterior' },
  newTab:        { combo: 'Ctrl+T',         label: 'Nova aba' },
  reopenTab:     { combo: 'Ctrl+Shift+T',   label: 'Reabrir última aba fechada' },
  toggleSidebar: { combo: 'Ctrl+B',         label: 'Mostrar/ocultar sidebar' },
  openMenu:      { combo: 'Ctrl+K',         label: 'Abrir/fechar menu' },
  settings:      { combo: 'Ctrl+,',         label: 'Configurações' },
  interrupt:     { combo: 'Esc',            label: 'Interromper' },
  send:          { combo: 'Ctrl+Enter',     label: 'Enviar prompt' },
  focusMode:     { combo: 'Ctrl+Shift+F',   label: 'Modo sem distrações' },
  searchChat:    { combo: 'Ctrl+F',         label: 'Buscar na conversa' },
  newWindow:     { combo: 'Ctrl+N',         label: 'Nova janela (app desktop)' },
}

/** Monta um texto de tooltip anexando o atalho, ex.: "Interromper (Esc)". */
export function withShortcut(text, id) {
  const s = SHORTCUTS[id]
  return s ? `${text} (${s.combo})` : text
}
