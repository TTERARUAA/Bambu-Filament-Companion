# Experimental components

The public Windows application does not import or expose the standalone authorization or direct-cloud/telemetry research modules (`account_client.py`, `direct_cloud.py`, `direct_telemetry.py`, `independent_login.py`, `independent_session.py`, and `secure_session.py`). Their adjacent tests use synthetic responses only.

These modules are retained in source for research transparency. They are not a supported login route, do not bypass Bambu Lab access controls, and must not be used to enter credentials or automate access until Bambu Lab confirms an allowed integration method. No user secrets or account data are embedded in them.

Physical EXT auto-detection is also experimental and disabled in the application. Users must select an EXT spool manually when the mapping is ambiguous or stale.
