import { useQuery } from '@tanstack/react-query'
import { api } from './client'
import type {
  AssetsPage,
  BenchmarksData,
  DerivativesData,
  EntityDetail,
  EntityRow,
  Envelope,
  FilingsData,
  Manifest,
  MatrixCell,
  MetricAllRow,
  MetricEntityRow,
  MirrorsData,
  Overview,
  ProvenanceRow,
  QualityData,
  SectorRow,
  SnapshotMeta,
} from './types'

const STALE = 60_000

export function useSnapshots() {
  return useQuery<SnapshotMeta[]>({
    queryKey: ['snapshots'],
    queryFn: async () => (await api.snapshots()).data,
    staleTime: STALE,
    retry: 1,
  })
}

export function useManifest(snapshot?: string) {
  return useQuery<Manifest>({
    queryKey: ['manifest', snapshot],
    queryFn: async () => api.manifest(snapshot!),
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useOverview(snapshot?: string) {
  return useQuery<Envelope<Overview>>({
    queryKey: ['overview', snapshot],
    queryFn: async () => api.overview(snapshot!),
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useEntities(snapshot?: string) {
  return useQuery<EntityRow[]>({
    queryKey: ['entities', snapshot],
    queryFn: async () => (await api.entities(snapshot!)).data,
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useEntityDetail(entityId: string | undefined, snapshot?: string) {
  return useQuery<EntityDetail>({
    queryKey: ['entity', entityId, snapshot],
    queryFn: async () => (await api.entity(entityId!, snapshot!)).data,
    enabled: Boolean(entityId && snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useSectors(snapshot?: string) {
  return useQuery<SectorRow[]>({
    queryKey: ['sectors', snapshot],
    queryFn: async () => (await api.sectors(snapshot!)).data,
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useSectorMatrix(snapshot?: string) {
  return useQuery<MatrixCell[]>({
    queryKey: ['sector-matrix', snapshot],
    queryFn: async () => (await api.sectorMatrix(snapshot!)).data,
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useBenchmarks(snapshot?: string) {
  return useQuery<BenchmarksData>({
    queryKey: ['benchmarks', snapshot],
    queryFn: async () => (await api.benchmarks(snapshot!)).data,
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useDerivatives(snapshot?: string) {
  return useQuery<DerivativesData>({
    queryKey: ['derivatives', snapshot],
    queryFn: async () => (await api.derivatives(snapshot!)).data,
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useMirrors(snapshot?: string) {
  return useQuery<MirrorsData>({
    queryKey: ['mirrors', snapshot],
    queryFn: async () => (await api.mirrors(snapshot!)).data,
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useFilings(snapshot?: string) {
  return useQuery<FilingsData>({
    queryKey: ['filings', snapshot],
    queryFn: async () => (await api.filings(snapshot!)).data,
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export type AssetQuery = {
  entity?: string
  sector?: string
  platform?: string
  type?: string
  q?: string
  review?: string
  page?: number
  page_size?: number
}

export function useAssets(snapshot: string | undefined, opts: AssetQuery) {
  return useQuery<AssetsPage>({
    queryKey: ['assets', snapshot, opts],
    queryFn: async () => (await api.assets(snapshot!, opts)).data,
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useMetrics24All(snapshot?: string, enabled = true) {
  return useQuery<MetricAllRow[]>({
    queryKey: ['metrics24-all', snapshot],
    queryFn: async () => (await api.metrics24(snapshot!, 'all')).data as MetricAllRow[],
    enabled: enabled && Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useMetrics24Entity(entityId: string | undefined, snapshot?: string) {
  return useQuery<MetricEntityRow[]>({
    queryKey: ['metrics24-entity', entityId, snapshot],
    queryFn: async () => (await api.metrics24(snapshot!, entityId!)).data as MetricEntityRow[],
    enabled: Boolean(entityId && snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useProvenance(
  snapshot: string | undefined,
  metricNo: number | null,
  entityId: string | null,
) {
  return useQuery<ProvenanceRow>({
    queryKey: ['provenance', snapshot, metricNo, entityId],
    queryFn: async () => (await api.provenance(snapshot!, metricNo!, entityId!)).data,
    enabled: metricNo !== null && Boolean(entityId && snapshot),
    staleTime: STALE,
    retry: 1,
  })
}

export function useQuality(snapshot?: string) {
  return useQuery<Envelope<QualityData>>({
    queryKey: ['quality', snapshot],
    queryFn: async () => api.quality(snapshot!),
    enabled: Boolean(snapshot),
    staleTime: STALE,
    retry: 1,
  })
}
