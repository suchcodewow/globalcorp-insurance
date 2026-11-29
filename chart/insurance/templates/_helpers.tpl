{{- define "insurance.name" -}}globalcorp-insurance{{- end -}}

{{- define "insurance.labels" -}}
app.kubernetes.io/name: {{ include "insurance.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | quote }}
app.kubernetes.io/part-of: globalcorp
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- define "insurance.selectorLabels" -}}
app.kubernetes.io/name: {{ include "insurance.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}
