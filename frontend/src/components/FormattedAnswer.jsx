export default function FormattedAnswer({ value }) {
  const content = String(value ?? '')
  const parts = content.split(/(\*\*[^*\n]+\*\*)/g)

  return (
    <span className="formatted-answer">
      {parts.map((part, index) =>
        part.startsWith('**') && part.endsWith('**') && part.length > 4
          ? <strong key={index}>{part.slice(2, -2)}</strong>
          : <span key={index}>{part}</span>
      )}
    </span>
  )
}