import { Routes, Route } from 'react-router-dom'
import { SnapshotProvider } from './components/SnapshotContext'
import { AppShell } from './components/AppShell'
import { Overview } from './pages/Overview'
import { Entities } from './pages/Entities'
import { EntityDetail } from './pages/EntityDetail'
import { Sectors } from './pages/Sectors'
import { Metrics24 } from './pages/Metrics24'
import { Assets } from './pages/Assets'
import { Compare } from './pages/Compare'
import { Quality } from './pages/Quality'

export default function App() {
  return (
    <SnapshotProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Overview />} />
          <Route path="entities" element={<Entities />} />
          <Route path="entities/:entityId" element={<EntityDetail />} />
          <Route path="sectors" element={<Sectors />} />
          <Route path="metrics24" element={<Metrics24 />} />
          <Route path="assets" element={<Assets />} />
          <Route path="compare" element={<Compare />} />
          <Route path="quality" element={<Quality />} />
        </Route>
      </Routes>
    </SnapshotProvider>
  )
}
