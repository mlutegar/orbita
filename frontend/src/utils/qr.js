// QR Code gerado LOCALMENTE no navegador (lib embutida no bundle).
// NUNCA usar serviço externo: o link pode conter o token de acesso.
import qrcode from 'qrcode-generator'

/** Devolve { size, path } — `path` é o `d` de um <path> SVG (1 unidade = 1 módulo). */
export function qrPath(text, margin = 2) {
  const qr = qrcode(0, 'M')   // tipo 0 = escolhe a menor versão que couber
  qr.addData(text)
  qr.make()
  const n = qr.getModuleCount()
  let d = ''
  for (let r = 0; r < n; r++) {
    for (let c = 0; c < n; c++) {
      if (qr.isDark(r, c)) d += `M${c + margin} ${r + margin}h1v1h-1z`
    }
  }
  return { size: n + margin * 2, path: d }
}
