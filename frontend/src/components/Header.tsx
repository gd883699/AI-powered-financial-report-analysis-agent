import { Circle } from 'lucide-react'

type HeaderProps = {
  model: string
  connected: boolean
}

export function Header({ model, connected }: HeaderProps) {
  return (
    <header className="app-header">
      <div>
        <h1>Financial Report Analysis</h1>
      </div>
      <div className="header-status" aria-label={connected ? '后端已连接' : '后端未连接'}>
        <Circle aria-hidden="true" className={connected ? 'online' : 'offline'} />
        <span>{model}</span>
      </div>
    </header>
  )
}
