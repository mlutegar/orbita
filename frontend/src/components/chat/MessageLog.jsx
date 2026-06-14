import React, { useEffect, useRef } from 'react'
import { useApp } from '../../context/AppContext'
import Message from './Message'

export default function MessageLog() {
  const { state } = useApp()
  const { activeKey, tabs } = state
  const logRef = useRef(null)

  const activeTab = activeKey ? tabs[activeKey] : null
  const items = activeTab?.items || []

  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight
    }
  }, [items])

  return (
    <div id="log" className="log" ref={logRef}>
      {items.map((item, i) => (
        <Message key={i} item={item} />
      ))}
    </div>
  )
}
