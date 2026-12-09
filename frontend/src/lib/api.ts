'use client';
import { QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { BASE_PATH, IS_DEMO, READ_ONLY_MSG, demoApi } from './demo';
import { tr } from './i18n';

export const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, refetchOnWindowFocus: false, retry: 1 } },
});

export function getToken() {
  return typeof window === 'undefined' ? null : localStorage.getItem('rayza.token');
}
export function getOrg() {
  return typeof window === 'undefined' ? null : localStorage.getItem('rayza.org');
}
export function setOrg(id: number) {
  localStorage.setItem('rayza.org', String(id));
  queryClient.invalidateQueries();
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  if (IS_DEMO) return demoApi(path, init, getOrg());
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const org = getOrg();
  if (org) headers['X-Org-Id'] = org;
  if (init.body && !(init.body instanceof FormData)) headers['Content-Type'] = 'application/json';
  const res = await fetch(`/api${path}`, { ...init, headers });
  if (res.status === 401 && typeof window !== 'undefined' && !path.startsWith('/auth')) {
    localStorage.removeItem('rayza.token');
    // Full reload on an expired session clears every cached query.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`${BASE_PATH}/login`);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, typeof body.detail === 'string' ? body.detail : 'Request failed');
  }
  return res.json();
}

export function useApi<T = any>(path: string | null, opts: { refetchInterval?: number } = {}) {
  return useQuery<T>({ queryKey: [path, getOrg()], queryFn: () => api<T>(path!), enabled: !!path, ...opts });
}

export function useAction<TBody = any, TRes = any>(
  fn: (body: TBody) => Promise<TRes>,
  { success, invalidate = true }: { success?: string | ((r: TRes) => string); invalidate?: boolean } = {},
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (r) => {
      if (success) toast.success(typeof success === 'function' ? success(r) : success);
      if (invalidate) qc.invalidateQueries();
    },
    onError: (e: Error) => (IS_DEMO && e.message === READ_ONLY_MSG ? toast.info(tr(e.message)) : toast.error(tr(e.message))),
  });
}

export const post = (path: string, body?: unknown) => api(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
