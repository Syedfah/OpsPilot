export function formatMoney(amount, currency) {
  if (amount === null || amount === undefined) return 'Not provided'

  try {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency,
    }).format(String(amount))
  } catch {
    return `${currency ?? ''} ${amount}`
  }
}

export function formatDateTime(value) {
  if (!value) return 'Not provided'

  const date = new Date(value)

  return Number.isNaN(date.getTime())
    ? String(value)
    : date.toLocaleString()
}

