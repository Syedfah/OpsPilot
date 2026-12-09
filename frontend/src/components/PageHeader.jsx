export default function PageHeader({ title, description, children }) {
  return (
    <div className="page-heading mb-4">
      <div>
        <h1>{title}</h1>
        <p className="text-secondary mb-0">{description}</p>
      </div>
      {children}
    </div>
  )
}