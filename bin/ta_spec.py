"""API description of this add-on, read by ta_core."""
ADDON = "TA-kubernetes_live_search_for_splunk"
ROOT = "ta_kubernetes_live_search_for_splunk"
STREAMS = {'kubernetes_live_search_events': {'sourcetype': 'kubernetes:event',
                                   'spec': {'handler': 'k8s_events',
                                            'headers': {'Authorization': 'Bearer {api_token}'},
                                            'url': '{url}/api/v1/events',
                                            'time': 'event_time'}}}
