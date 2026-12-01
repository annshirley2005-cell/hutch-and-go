"""Static files storage that busts the browser cache on every file change."""
import os

from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import StaticFilesStorage


class MtimeCacheBustStorage(StaticFilesStorage):
    """Append the file's modification time to its URL.

    Django's development server does not send a ``Cache-Control`` header for
    static files. Browsers then fall back to "heuristic caching" and are free
    to reuse an old copy of a file without even asking the server. That is how
    a stale ``script.js`` kept running in the browser after it had been edited
    on disk, which stopped the login and sign-up forms from ever reaching the
    server.

    Adding the modification time as a query string changes the URL whenever the
    file changes, so the browser is forced to download the new version
    immediately. A plain ``{% static %}`` tag keeps working unchanged.

    Example::

        {% static 'js/script.js' %}
        -> /static/js/script.js?v=1757049743
    """

    def url(self, name):
        url = super().url(name)
        return "%s?v=%d" % (url, self._mtime(name))

    def _mtime(self, name):
        """Return the file's mtime as an int, or 0 if it cannot be determined.

        ``finders.find`` locates the file through STATICFILES_DIRS and the app
        directories, so this works without STATIC_ROOT being set. Note that
        ``StaticFilesStorage.path()`` cannot be used here because it raises
        ImproperlyConfigured when STATIC_ROOT is None, as it is in development.
        """
        try:
            absolute_path = finders.find(name)
        except Exception:
            return 0

        if not absolute_path:
            return 0

        try:
            return int(os.path.getmtime(absolute_path))
        except OSError:
            return 0
