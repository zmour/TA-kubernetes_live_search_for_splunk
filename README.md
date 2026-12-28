# Kubernetes Live Search Add-on for Splunk

**Download:** [TA-kubernetes_live_search_for_splunk-1.0.0.tgz](https://github.com/zmour/TA-kubernetes_live_search_for_splunk/releases/latest)

Asks the Kubernetes API from the Splunk search bar: pods, nodes, deployments, events and pod logs, as they are now. Nothing is indexed. An optional input keeps the events of the cluster.

- Version: 1.0.0
- Author: Ali Zemour (ali.zemour@gmail.com)
- Works with: Splunk Cloud Platform, Splunk Enterprise 9.x and 10.x, Splunk Enterprise Security
- CIM data models: Alerts

## Data collected

| Input | Source type | CIM |
|---|---|---|
| Events of the cluster | `kubernetes:event` | Alerts |

## Install

1. Install the add-on on the search heads. On Splunk Enterprise with a distributed setup, install it on the heavy forwarder that runs the inputs and on the indexers too.
2. Splunk Cloud: install it from the app browser, inputs run on the search head (Victoria Experience) or on the IDM (Classic Experience).

## Get access to the source

1. Create a service account with a role that can only get, list and read logs. Do not give access to secrets: the add-on refuses to read them anyway.

       kubectl create serviceaccount splunk-read -n kube-system
       kubectl create clusterrolebinding splunk-read --clusterrole=view --serviceaccount=kube-system:splunk-read
       kubectl create token splunk-read -n kube-system --duration=8760h

2. The role view does not include nodes: add get and list on nodes if you need them.
3. Create the account, then search:

       | k8slive account=prod kind=pods namespace=payments | table name phase ready restarts reason
       | k8slive account=prod pod=api-7d9f namespace=payments previous=true limit=200

4. The roles admin, sc_admin and power can use the command. They also need the capability list_storage_passwords.

## Configure

1. Open the add-on, then **Configuration > Account > Add**. Secrets are encrypted by Splunk.
2. If your Splunk server goes through a proxy, fill in **Configuration > Proxy**. Every call of the add-on uses it.
3. Open **Inputs > Create New Input**, choose the account, the index and the interval.

## Check

```
sourcetype IN ("kubernetes:event") | stats count by sourcetype, event_class
```

Logs of the add-on: `index=_internal source=*ta-kubernetes_live_search_for_splunk*`. Set the level to DEBUG in **Configuration > Logging** for details.

## How the collection works

- The position is kept in the KV store: a restart neither loses nor repeats events.
- HTTP 429 and 5xx answers are retried up to 5 times, with the delay asked by the service (Retry-After).
- If a poll fails half-way, the next one fills the gap. Delivery is at least once.
- Only https is allowed, and redirects are refused so that a credential never reaches another host.

## Third-party software

requests, urllib3, certifi, idna, charset-normalizer, PySocks, solnlib, splunktaucclib, splunk-sdk, defusedxml, sortedcontainers. Their licenses are in the `lib` folder.

Kubernetes is a trademark of its owner. This add-on is not affiliated with or endorsed by Kubernetes.

## License

Apache-2.0. Bundled libraries keep their own license.

## Release notes 1.0.1

- Fixed: the bundled Python libraries now work with both Python 3.9 and Python 3.13. Version 1.0.0 failed to start on Python 3.9.

## Screenshots

The values are samples.

![Inputs](.github/screenshots/1_inputs.png)

![New input](.github/screenshots/2_new_input.png)

![Account](.github/screenshots/3_account.png)

![New account](.github/screenshots/4_new_account.png)

![Proxy](.github/screenshots/5_proxy.png)
