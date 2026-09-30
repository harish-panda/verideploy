import type { CatalogProject, CatalogWorkload } from './types'

/** One row per service; a project without services still gets a row so it stays visible. */
export type ServiceRow = { project: CatalogProject; workload: CatalogWorkload | null }

export function serviceRows(projects: CatalogProject[]): ServiceRow[] {
  return projects.flatMap((project): ServiceRow[] =>
    project.workloads.length ? project.workloads.map((workload) => ({ project, workload })) : [{ project, workload: null }],
  )
}
