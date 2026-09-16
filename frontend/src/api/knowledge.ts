import http from './client'
import type {
  Collection,
  Connector,
  KnowledgeBindingCreate,
  KnowledgeBindingDetail,
  KnowledgeBindingSummary,
  TestSearchResponse,
} from '@/types'

/** 知识库联动接口（对应后端 /api/v1/knowledge）。 */
export const knowledgeApi = {
  connectors(): Promise<Connector[]> {
    return http.get('/v1/knowledge/connectors').then((r) => r.data)
  },
  collections(connectorId?: string): Promise<Collection[]> {
    return http
      .get('/v1/knowledge/collections', { params: connectorId ? { connectorId } : {} })
      .then((r) => r.data)
  },
  bindings(projectId?: string): Promise<KnowledgeBindingSummary[]> {
    return http
      .get('/v1/knowledge/bindings', { params: projectId ? { projectId } : {} })
      .then((r) => r.data)
  },
  getBinding(id: string): Promise<KnowledgeBindingDetail> {
    return http.get(`/v1/knowledge/bindings/${id}`).then((r) => r.data)
  },
  createBinding(payload: KnowledgeBindingCreate): Promise<KnowledgeBindingDetail> {
    return http.post('/v1/knowledge/bindings', payload).then((r) => r.data)
  },
  deleteBinding(id: string): Promise<void> {
    return http.delete(`/v1/knowledge/bindings/${id}`).then(() => undefined)
  },
  testSearch(query: string, collectionId?: string): Promise<TestSearchResponse> {
    return http
      .get('/v1/knowledge/test-search', { params: { query, ...(collectionId ? { collectionId } : {}) } })
      .then((r) => r.data)
  },
}
