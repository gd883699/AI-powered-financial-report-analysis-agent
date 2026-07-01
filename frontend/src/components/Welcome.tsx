import { BookOpen } from 'lucide-react'

const examples = [
  '总结这份年报的核心经营表现',
  '提取营业收入、净利润和现金流变化',
  '识别财报中的主要风险和不确定性',
]

type WelcomeProps = {
  onExample: (question: string) => void
}

export function Welcome({ onExample }: WelcomeProps) {
  return (
    <section className="welcome">
      <div className="welcome-mark">
        <BookOpen aria-hidden="true" />
      </div>
      <h2>智能财报分析</h2>
      <div className="example-grid">
        {examples.map((example) => (
          <button key={example} type="button" onClick={() => onExample(example)}>
            {example}
          </button>
        ))}
      </div>
    </section>
  )
}
