import { BookOpen } from 'lucide-react'

const examples = [
  '解释 LangGraph，并给我一个 7 天学习计划',
  '根据我的笔记总结 RAG 的核心流程',
  '帮我把今天的学习重点整理成清单',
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
      <h2>个人学习知识库</h2>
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
