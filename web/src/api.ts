export type User = { id: number; username: string; role: 'admin' | 'doctor'; active?: boolean }
export type Box = { slice: number; label: string; confidence: number; x: number; y: number; w: number; h: number }
export type PipelineEvidence = {
  source: 'dicom'|'nifti'|'synthetic'
  segmentation: 'heuristic'|'synthetic'
  detection: 'exploratory'|'yolo'|'synthetic'
  classification: 'density'|'yolo'|'synthetic'
  foreground_voxels: number
  foreground_mm3: number
  exploratory_total?: number
  exploratory_truncated?: boolean
  exploratory_method?: string | null
}
export type ExploratoryCandidate = {
  slice:number; start_slice:number; end_slice:number; label:string
  hu:number; voxels:number; x:number; y:number; w:number; h:number
}
export type Meta = {
  width: number; height: number; depth: number; spacing: number[]; center: number
  boxes: Box[]; evaluated: boolean; model: string | null
  pipeline?: PipelineEvidence | null; exploratory?: ExploratoryCandidate[]
}
export type Report = { version: number; content: string; created_at: string; current: boolean; model: string | null }
export type Study = {
  id: string; name: string; created_at: string
  status: 'ready' | 'queued' | 'running' | 'done' | 'failed'
  stage: string; progress: number; demo: boolean; error: string | null
  meta: Meta | null; reports: Report[]
}
export const date = (iso: string) => new Date(iso).toLocaleString('zh-CN', {
  month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false
})
export const message = (error: unknown) => error instanceof Error ? error.message : '操作失败'
export const token = () => sessionStorage.getItem('arterylab')
export async function request(path: string, method = 'GET', body?: unknown, signal?: AbortSignal) {
  const headers = new Headers()
  const session = token()
  if (session) headers.set('Authorization', 'Bearer ' + session)
  const data = body instanceof FormData ? body : JSON.stringify(body)
  if (typeof data === 'string') headers.set('Content-Type', 'application/json')
  const res = await fetch('/api' + path, { method, headers, body: data, signal, cache: 'no-store' })
  if (!res.ok) {
    if (res.status === 401 && session && token() === session) window.dispatchEvent(new Event('expired'))
    const detail = (await res.json().catch(() => ({}))).detail
    throw new Error(typeof detail === 'string' ? detail : '请求失败，请检查输入和服务状态 (' + res.status + ')')
  }
  return res
}
export async function api<Result = unknown>(path: string, method?: string, body?: unknown): Promise<Result> {
  const response = await request(path, method, body)
  return response.status === 204 ? undefined as Result : response.json()
}
export const filePath = (id: string, filename: string) => '/cases/' + id + '/files/' + filename
