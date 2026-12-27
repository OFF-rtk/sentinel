# The location file

The engine turns an IP address into a city and country with MaxMind's free **GeoLite2 City** file. It is not in this
repo: MaxMind's licence limits passing it on (P-005). **Without it the engine runs, says so once in its log, and
every place is "unknown".**

## Add it, with your own MaxMind account
1. Make a free account at <https://www.maxmind.com/en/geolite2/signup>.
2. In the account, open **Manage License Keys** and make a key. Note the account ID and the key; keep the key private.
3. In a terminal, at the top of this repo, run this. It asks for both and doesn't store them:
   ```bash
   read -rp "Account ID: " ID; read -rsp "License key: " KEY; echo
   curl -fL -K - -o /tmp/geolite.tar.gz \
     "https://download.maxmind.com/geoip/databases/GeoLite2-City/download?suffix=tar.gz" <<< "user = \"$ID:$KEY\""
   tar -xzf /tmp/geolite.tar.gz -C engine/assets --strip-components=1 --wildcards '*.mmdb'
   rm /tmp/geolite.tar.gz; unset KEY
   ```
4. Restart the engine: `docker compose restart engine`. The warning about `GeoLite2-City.mmdb` is gone from
   `docker compose logs engine`.

Git ignores the file. MaxMind updates it every week; run step 3 again for a newer one.
