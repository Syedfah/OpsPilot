import { useState } from 'react'

function localDate() {
  const now = new Date()

  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')

  return `${year}-${month}-${day}`
}

export default function PurchaseOrderForm({
  order,
  vendors,
  saving,
  onSave,
  onCancel,
}) {
  const [form, setForm] = useState({
    po_number: order?.po_number ?? '',
    vendor_id: order?.vendor_id ?? '',
    order_date: order?.order_date ?? localDate(),
    expected_delivery_date: order?.expected_delivery_date ?? '',
    total_amount: order?.total_amount ?? '',
    currency: order?.currency ?? 'INR',
  })

  const [error, setError] = useState('')

  const availableVendors = vendors.filter(
    vendor =>
      vendor.is_active ||
      vendor.vendor_id === order?.vendor_id
  )

  function change(event) {
    const { name, value } = event.target

    setForm(previous => ({
      ...previous,
      [name]: value,
    }))
  }

  async function submit(event) {
    event.preventDefault()

    if (saving) return

    setError('')

    const poNumber = form.po_number.trim()
    const currency = form.currency.trim().toUpperCase()
    const amount = String(form.total_amount).trim()
    const vendorId = Number(form.vendor_id)

    if (poNumber.length < 2 || poNumber.length > 50) {
      setError('PO number must contain 2 to 50 characters.')
      return
    }

    if (!Number.isInteger(vendorId) || vendorId <= 0) {
      setError('Please select a valid vendor.')
      return
    }

    if (!/^\d+(\.\d{1,2})?$/.test(amount) || Number(amount) <= 0) {
      setError('Enter a positive amount with up to two decimal places.')
      return
    }

    if (!/^[A-Z]{3}$/.test(currency)) {
      setError('Enter a three-letter currency code.')
      return
    }

    if (
      form.expected_delivery_date &&
      form.expected_delivery_date < form.order_date
    ) {
      setError('Delivery date cannot be before the order date.')
      return
    }

    const payload = {
      po_number: poNumber,
      vendor_id: vendorId,
      order_date: form.order_date,
      expected_delivery_date: form.expected_delivery_date || null,
      total_amount: amount,
      currency,
    }

    try {
      await onSave(payload)
    } catch (err) {
      setError(err.message || 'Unable to save purchase order.')
    }
  }

  return (
    <form onSubmit={submit}>
      {error && (
        <div className="alert alert-danger" role="alert">
          {error}
        </div>
      )}

      <fieldset disabled={saving}>
        <div className="row g-3">
          <div className="col-md-6">
            <label htmlFor="po-number" className="form-label">
              PO number *
            </label>
            <input
              id="po-number"
              name="po_number"
              className="form-control"
              value={form.po_number}
              onChange={change}
              minLength={2}
              maxLength={50}
              required
            />
          </div>

          <div className="col-md-6">
            <label htmlFor="po-vendor" className="form-label">
              Vendor *
            </label>
            <select
              id="po-vendor"
              name="vendor_id"
              className="form-select"
              value={form.vendor_id}
              onChange={change}
              required
            >
              <option value="">Select vendor</option>

              {availableVendors.map(vendor => (
                <option
                  key={vendor.vendor_id}
                  value={vendor.vendor_id}
                >
                  {vendor.vendor_name}
                  {!vendor.is_active ? ' (Inactive)' : ''}
                </option>
              ))}
            </select>

            {availableVendors.length === 0 && (
              <div className="form-text text-danger">
                No active vendors available.
              </div>
            )}
          </div>

          <div className="col-md-6">
            <label htmlFor="po-date" className="form-label">
              Order date *
            </label>
            <input
              id="po-date"
              type="date"
              name="order_date"
              className="form-control"
              value={form.order_date}
              onChange={change}
              required
            />
          </div>

          <div className="col-md-6">
            <label htmlFor="po-delivery" className="form-label">
              Expected delivery date
            </label>
            <input
              id="po-delivery"
              type="date"
              name="expected_delivery_date"
              className="form-control"
              value={form.expected_delivery_date}
              min={form.order_date}
              onChange={change}
            />
          </div>

          <div className="col-md-8">
            <label htmlFor="po-amount" className="form-label">
              Total amount *
            </label>
            <input
              id="po-amount"
              name="total_amount"
              type="number"
              min="0.01"
              step="0.01"
              className="form-control"
              value={form.total_amount}
              onChange={change}
              required
            />
          </div>

          <div className="col-md-4">
            <label htmlFor="po-currency" className="form-label">
              Currency *
            </label>
            <input
              id="po-currency"
              name="currency"
              className="form-control text-uppercase"
              value={form.currency}
              onChange={change}
              maxLength={3}
              required
            />
          </div>
        </div>

        <div className="alert alert-light border mt-3 mb-0">
          {order
            ? `Current status: ${order.status}. Status is not changed by this form.`
            : 'New purchase orders use the backend default pending status.'}
        </div>

        <div className="d-flex justify-content-end gap-2 mt-4">
          <button
            type="button"
            className="btn btn-light border"
            onClick={onCancel}
          >
            Cancel
          </button>

          <button
            type="submit"
            className="btn btn-primary"
          >
            {saving
              ? 'Saving...'
              : order
                ? 'Save changes'
                : 'Create purchase order'}
          </button>
        </div>
      </fieldset>
    </form>
  )
}