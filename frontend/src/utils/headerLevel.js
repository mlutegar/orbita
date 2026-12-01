/**
 * Nível de compactação do header da aba pela LARGURA REAL da barra (não da janela:
 * com a sidebar aberta a barra é menor que a janela).
 *   0 = tudo visível (portas, modo, modelo, browser, nova aba)
 *   1 = some modelo, browser, nova aba, custo e "+" (vão para o menu ⋯)
 *   2 = some também portas e modo (vão para o menu ⋯); fica só nome + ⋯
 * O nome do projeto/aba nunca some em nenhum nível.
 */
export const HDR_FULL_MIN = 860
export const HDR_COMPACT_MIN = 560

export function headerLevel(width) {
  if (!width || width >= HDR_FULL_MIN) return 0
  if (width >= HDR_COMPACT_MIN) return 1
  return 2
}
