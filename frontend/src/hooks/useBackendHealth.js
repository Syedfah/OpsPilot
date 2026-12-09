import { useEffect, useState } from 'react'
import { api } from '../api/client'

export default function useBackendHealth() {
  const [status, setStatus] = useState('checking')

  useEffect(() => {
    let active = true
    let checking = false

    async function check() {
      if (checking) return
      checking = true

      try {
        const result = await api.health()

        if (active) {
          setStatus(result.status === 'healthy' ? 'online' : 'offline')
        }
      } catch {
        if (active) setStatus('offline')
      } finally {
        checking = false
      }
    }

    check()

    const timer = setInterval(check, 15000)

    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  return status
}