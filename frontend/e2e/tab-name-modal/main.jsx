import React, { useState } from 'react'
import { createRoot } from 'react-dom/client'
import '../../src/index.css'
import TabNameModal from '../../src/components/TabNameModal'
import { duplicateName } from '../../src/utils/tabName'
window.__ev = []
const models = [{id:'claude-opus-5-5',name:'Claude Opus 5.5'},{id:'claude-sonnet-5-5',name:'Claude Sonnet 5.5'},{id:'claude-haiku-5-5',name:'Claude Haiku 5.5'}]
function App() {
  const [open, setOpen] = useState(true)
  window.__reopen = () => setOpen(true)
  return open ? <TabNameModal mode="duplicate" title="Duplicar aba" projectPath="C:\proj\api"
    initialName={duplicateName('API')} models={models} initialModel="claude-opus-5-5" defaultModelId="claude-sonnet-5-5"
    groups={[{id:'g1',name:'Back'},{id:'g2',name:'Front'}]} initialGroupId="g2" showTag initialTag="testando"
    showRemember={false} confirmLabel="Duplicar"
    onCancel={() => { window.__ev.push({cancel:true}); setOpen(false) }}
    onConfirm={v => { window.__ev.push({confirm:v}); setOpen(false) }} /> : null
}
createRoot(document.getElementById('r')).render(<App />)
