# First Official Client Release — versioning decision

User approved retaining **19.0.2.0.42** and all migrations on 2026-11-15. Requested initial label 19.0.1.0.0 was not applied. Commercial release name: **First Official Client Release**; technical version: **19.0.2.0.42**. A first commercial handover does not require resetting the technical version counter.

Previous working manifest: 19.0.2.0.42 (reviewed Git HEAD still has 19.0.2.0.41). New official release manifest: 19.0.2.0.42. No database downgrade, version reset or installed-version SQL edit performed.

Read-only queries confirmed installed 19.0.2.0.42 in nx_tailor_audit_docs_fresh_20261115, nx_tailor_audit_docs_upgrade_20261115 and nx_tailor_audit_legacy_upgrade_20261114. The available PostgreSQL catalog had no database names matching client/staging; this does not prove no deployment exists on another host or under another name. External client/staging deployment history remains unconfirmed, so higher-version upgrade support is preserved.

Future releases must use a greater compatible technical version, with versioned migrations for existing databases. Never lower the manifest to 19.0.1.0.0 for an installed .42 database. No existing migration is re-numbered or deleted. Existing .42 databases will not rerun .42 migrations merely because metadata changed; future required data changes need a newer version.

Author remains exactly `NerithonX Technologies`; Developer and Maintainer are `Sangar`; website https://nerithonx.com and LGPL-3 retained. Manifest description now accurately advertises browser/Print All 3/PDF rather than unsupported ZIP download. No business logic changed.
