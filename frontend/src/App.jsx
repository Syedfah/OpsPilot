import { lazy, Suspense } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import LoadingState from './components/LoadingState'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Vendors = lazy(() => import('./pages/Vendors'))
const PurchaseOrders = lazy(() => import('./pages/PurchaseOrders'))
const Invoices = lazy(() => import('./pages/Invoices'))
const Documents = lazy(() => import('./pages/Documents'))
const PolicyAssistant = lazy(() => import('./pages/PolicyAssistant'))
const Workflows = lazy(() => import('./pages/Workflows'))
const Approvals = lazy(() => import('./pages/Approvals'))
const AuditHistory = lazy(() => import('./pages/AuditHistory'))
const SystemStatus = lazy(() => import('./pages/SystemStatus'))

function Page({ component: Component }) {
  return (
    <Suspense fallback={<LoadingState />}>
      <Component />
    </Suspense>
  )
}

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Page component={Dashboard} />} />
        <Route path="/vendors" element={<Page component={Vendors} />} />
        <Route path="/purchase-orders" element={<Page component={PurchaseOrders} />} />
        <Route path="/invoices" element={<Page component={Invoices} />} />
        <Route path="/documents" element={<Page component={Documents} />} />
        <Route path="/policy-assistant" element={<Page component={PolicyAssistant} />} />
        <Route path="/workflows" element={<Page component={Workflows} />} />
        <Route path="/approvals" element={<Page component={Approvals} />} />
        <Route path="/audit" element={<Page component={AuditHistory} />} />
        <Route path="/system" element={<Page component={SystemStatus} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}