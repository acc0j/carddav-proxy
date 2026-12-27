# CardDAV-Proxy

On macOS, it is not possible to sync multiple address books from a CardDAV server. For some reason, it only syncs the
first one and no more. This is a small tool that tries to fix that problem by setting up a proxy in front of the
CardDAV server, intercepting the traffic and only returning one address book at a time.

## Disclaimers

* This tool is provided without any guarantees. My focus has been ease of development, not high performance. It is
  sufficient for my use case, though many performance improvements could be applied.
* This has been tested with macOS Sonoma (14) and Nextcloud 27, up to macOS Golden Gate (27) and Nextcloud 35. It is
  tailored to work specifically with Nextcloud, where the address books are available on
  https://nextcloud.yourdomain.com/remote.php/dav/addressbooks.
* In the logs, you may see every action happen twice: first without credentials, resulting in a 401 error, and then
  with credentials and succeeding. This is normal HTTP authentication behaviour: the client waits for the server to ask
  for credentials before sending them. It adds a small extra request per action, but is otherwise harmless.

## Deployment

You need a functioning CardDAV server on a domain name, e.g. nextcloud.yourdomain.com. This proxy must be deployed on a
separate domain name, e.g. nextcloud-dav.yourdomain.com, using a reverse proxy such as nginx.

![proxy setup](img/CardDAV-Proxy.png)

The proxy only forwards the paths that are needed for CardDAV: `/.well-known/carddav`, `/remote.php/dav/`, and everything
below `/remote.php/dav/addressbooks/` and `/remote.php/dav/principals/`. Everything else, such as the Nextcloud web
interface, files and calendars, returns a 404 error.

A docker image for CardDAV-Proxy is available on Docker Hub: https://hub.docker.com/r/vojeroen/carddav-proxy. The
container listens on port 8000:

```bash
docker run -d --name carddav-proxy -p 127.0.0.1:8000:8000 \
  -e UPSTREAM_SERVER=https://nextcloud.yourdomain.com \
  -e THIS_SERVER=https://nextcloud-dav.yourdomain.com \
  vojeroen/carddav-proxy
```

It is configured with the following environment variables. Specify the servers as full URLs, including `https://` and
without a trailing slash.

* `UPSTREAM_SERVER` (required): URL of the CardDAV server, e.g. "https://nextcloud.yourdomain.com".
* `THIS_SERVER` (recommended): URL of the CardDAV-Proxy, e.g. "https://nextcloud-dav.yourdomain.com". Without it,
  redirects from the CardDAV server will bypass the proxy.
* `LOG_LEVEL`: log level of the application, "INFO" by default. **Warning: when set to "DEBUG", your credentials and
  the contents of your contacts will be logged.**
* `UPSTREAM_CONNECT_TIMEOUT`: timeout in seconds for connecting to the upstream server, "5" by default.
* `UPSTREAM_READ_TIMEOUT`: timeout in seconds for reading the upstream response, "30" by default.

A very basic server section for nginx (1.25.1 or later) looks like this. It assumes that nginx can reach the container
as `carddav-proxy`, e.g. on a shared Docker network. Extend it with your own SSL hardening and security headers.

```
server {
    listen 443 ssl;
    http2 on;
    server_name nextcloud-dav.yourdomain.com;
    ssl_certificate /etc/ssl/nginx.crt;
    ssl_certificate_key /etc/ssl/nginx.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://carddav-proxy:8000/;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

### Client IP addresses

Nextcloud slows down and eventually blocks IP addresses with too many failed logins. By default, it sees all users of
the proxy as a single IP address, so anyone could lock out all of them. To prevent this, configure both of these:

* **nginx:** keep the `proxy_set_header X-Forwarded-For $remote_addr;` line from the example. It replaces any value sent
  by the client, which could otherwise be used to evade the blocking. Do not use `$proxy_add_x_forwarded_for` here, and
  do not make port 8000 reachable without going through nginx.
* **Nextcloud:** add the IP address from which CardDAV-Proxy connects to Nextcloud to
  [`trusted_proxies`](https://docs.nextcloud.com/server/latest/admin_manual/configuration_server/reverse_proxy_configuration.html).
  If you already have trusted proxies, use the next free number instead of `0`:

  ```bash
  php occ config:system:set trusted_proxies 0 --value="<IP address of CardDAV-Proxy>"
  ```

If Nextcloud has its own reverse proxy in front of it, that one must also be trusted, and it must add to the
`X-Forwarded-For` header for requests from CardDAV-Proxy instead of replacing it.

## macOS account configuration

When you add a new CardDAV account, specify the username as `<your user ID>#<address book name to sync>`, and set the
CardDAV-Proxy domain as server address. Add one account for every address book you have.

* Use your Nextcloud user ID, not your email address: it is used in the URL of the address book.
* Use the address book name as it appears in its URL, not its display name. For example, for an address book "My Work"
  with URL `https://nextcloud.yourdomain.com/remote.php/dav/addressbooks/users/alice/my-work/`, the username is
  `alice#my-work`. If the name does not match, no address books are returned.

![macos configuration](img/MacOS-account-configuration.png)

## Development

CardDAV-Proxy is a Flask application, written for Python 3.14. Set up a virtual environment with all dependencies:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r container/requirements.txt -r requirements-dev.txt
```

Run the tests:

```bash
pytest
```

Run the application on http://localhost:8000:

```bash
cd src
UPSTREAM_SERVER=https://nextcloud.yourdomain.com THIS_SERVER=http://localhost:8000 \
  gunicorn --bind=127.0.0.1:8000 main:app
```
