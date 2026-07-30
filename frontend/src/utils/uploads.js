// Upload com progresso real + cancelamento (AbortController via XHR).
//
// Cada upload em andamento registra uma função de abort num registry global,
// para que qualquer componente (ex.: o chip de anexo) possa cancelá-lo pelo id.

const registry = new Map()

export function registerUpload(id, abortFn) {
  registry.set(id, abortFn)
}

export function finishUpload(id) {
  registry.delete(id)
}

// Cancela um upload em andamento pelo id (no-op se já terminou).
export function abortUpload(id) {
  const fn = registry.get(id)
  if (fn) { try { fn() } catch {} }
  registry.delete(id)
}

// Faz POST de um FormData com callback de progresso (0-100).
// Retorna { promise, abort }. A promise resolve com o JSON da resposta.
export function uploadWithProgress(url, formData, onProgress) {
  const xhr = new XMLHttpRequest()
  const promise = new Promise((resolve, reject) => {
    xhr.open('POST', url)
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    }
    xhr.onload = () => {
      let j = null
      try { j = JSON.parse(xhr.responseText) } catch {}
      if (xhr.status >= 200 && xhr.status < 300 && j) resolve(j)
      else reject(new Error((j && j.error) || ('HTTP ' + xhr.status)))
    }
    xhr.onerror = () => reject(new Error('erro de rede'))
    xhr.onabort = () => {
      const err = new Error('cancelado')
      err.aborted = true
      reject(err)
    }
    xhr.send(formData)
  })
  return { promise, abort: () => xhr.abort() }
}
