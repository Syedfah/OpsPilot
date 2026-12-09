import { useState } from 'react'

const emptyVendor = {
  vendor_name: '',
  email: '',
  phone: '',
  tax_id: '',
  address: '',
}

export default function VendorForm({
  vendor,
  onSave,
  onCancel,
  saving,
}) {
  const [form, setForm] = useState(() => ({
    ...emptyVendor,
    ...Object.fromEntries(
      Object.keys(emptyVendor).map(key => [
        key,
        vendor?.[key] ?? '',
      ])
    ),
  }))

  const [error, setError] = useState('')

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

    const name = form.vendor_name.trim()

    if (name.length < 2 || name.length > 150) {
      setError('Vendor name must contain 2 to 150 characters.')
      return
    }

    const payload = {
      vendor_name: name,
      email: form.email.trim() || null,
      phone: form.phone.trim() || null,
      tax_id: form.tax_id.trim() || null,
      address: form.address.trim() || null,
    }

    try {
      await onSave(payload)
    } catch (err) {
      setError(err.message || 'Unable to save vendor.')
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
          <div className="col-12">
            <label htmlFor="vendor-name" className="form-label">
              Vendor name <span className="text-danger">*</span>
            </label>

            <input
              id="vendor-name"
              name="vendor_name"
              className="form-control"
              value={form.vendor_name}
              onChange={change}
              minLength={2}
              maxLength={150}
              required
              placeholder="Enter supplier name"
            />
          </div>

          <div className="col-md-6">
            <label htmlFor="vendor-email" className="form-label">
              Email address
            </label>

            <input
              id="vendor-email"
              type="email"
              name="email"
              className="form-control"
              value={form.email}
              onChange={change}
              placeholder="supplier@example.com"
            />
          </div>

          <div className="col-md-6">
            <label htmlFor="vendor-phone" className="form-label">
              Phone number
            </label>

            <input
              id="vendor-phone"
              type="tel"
              name="phone"
              className="form-control"
              value={form.phone}
              onChange={change}
              maxLength={20}
              placeholder="Contact number"
            />
          </div>

          <div className="col-12">
            <label htmlFor="vendor-tax" className="form-label">
              Tax ID / GSTIN
            </label>

            <input
              id="vendor-tax"
              name="tax_id"
              className="form-control"
              value={form.tax_id}
              onChange={change}
              maxLength={30}
              placeholder="Tax registration identifier"
            />
          </div>

          <div className="col-12">
            <label htmlFor="vendor-address" className="form-label">
              Address
            </label>

            <textarea
              id="vendor-address"
              name="address"
              className="form-control"
              value={form.address}
              onChange={change}
              maxLength={500}
              rows={3}
              placeholder="Supplier address"
            />

            <div className="form-text">
              {form.address.length}/500 characters
            </div>
          </div>
        </div>

        <div className="d-flex justify-content-end gap-2 mt-4">
          <button
            type="button"
            className="btn btn-light border"
            onClick={onCancel}
          >
            Cancel
          </button>

          <button type="submit" className="btn btn-primary">
            {saving ? (
              <>
                <span className="spinner-border spinner-border-sm me-2" />
                Saving...
              </>
            ) : (
              <>
                <i className="bi bi-check2 me-2" />
                {vendor ? 'Save changes' : 'Create vendor'}
              </>
            )}
          </button>
        </div>
      </fieldset>
    </form>
  )
}