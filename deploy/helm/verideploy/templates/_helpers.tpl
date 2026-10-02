{{- define "verideploy.name" -}}{{ .Release.Name }}-verideploy{{- end -}}

{{- define "verideploy.labels" -}}
app.kubernetes.io/part-of: verideploy
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{- define "verideploy.secretName" -}}
{{- if .Values.secrets.existingSecret -}}{{ .Values.secrets.existingSecret }}{{- else -}}{{ include "verideploy.name" . }}-secrets{{- end -}}
{{- end -}}

{{/* Settings shared by the API and the worker. */}}
{{- define "verideploy.env" -}}
- name: VERIDEPLOY_ENVIRONMENT
  value: {{ .Values.environment | quote }}
- name: VERIDEPLOY_DATABASE_URL
  valueFrom: { secretKeyRef: { name: {{ include "verideploy.secretName" . }}, key: database-url } }
- name: VERIDEPLOY_OIDC_HS256_SECRET
  valueFrom: { secretKeyRef: { name: {{ include "verideploy.secretName" . }}, key: oidc-hs256-secret } }
- name: VERIDEPLOY_BOOTSTRAP_ADMIN_PASSWORD
  valueFrom: { secretKeyRef: { name: {{ include "verideploy.secretName" . }}, key: bootstrap-admin-password } }
- name: VERIDEPLOY_MCP_CLIENT_SECRET
  valueFrom: { secretKeyRef: { name: {{ include "verideploy.secretName" . }}, key: mcp-client-secret } }
- name: VERIDEPLOY_MFA_ENCRYPTION_KEY
  valueFrom: { secretKeyRef: { name: {{ include "verideploy.secretName" . }}, key: mfa-encryption-key } }
- name: VERIDEPLOY_JOB_DISPATCH
  value: worker
- name: VERIDEPLOY_JOB_TIMEOUT_SECONDS
  value: {{ .Values.jobs.timeoutSeconds | quote }}
- name: VERIDEPLOY_JOB_MAX_ATTEMPTS
  value: {{ .Values.jobs.maxAttempts | quote }}
- name: VERIDEPLOY_MONITORING_ENABLED
  value: {{ .Values.monitoring.enabled | quote }}
- name: VERIDEPLOY_MONITORING_INTERVAL_SECONDS
  value: {{ .Values.monitoring.intervalSeconds | quote }}
- name: VERIDEPLOY_MONITORING_RETENTION_DAYS
  value: {{ .Values.monitoring.retentionDays | quote }}
- name: VERIDEPLOY_MONITORING_ALLOWED_HOSTS
  value: {{ .Values.monitoring.allowedHosts | quote }}
- name: VERIDEPLOY_DATABASE_POOL_SIZE
  value: {{ .Values.database.poolSize | quote }}
- name: VERIDEPLOY_DATABASE_MAX_OVERFLOW
  value: {{ .Values.database.maxOverflow | quote }}
{{- end -}}

{{- define "verideploy.podSecurity" -}}
runAsNonRoot: true
runAsUser: 10001
runAsGroup: 10001
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{- define "verideploy.containerSecurity" -}}
allowPrivilegeEscalation: false
capabilities:
  drop: ["ALL"]
{{- end -}}
