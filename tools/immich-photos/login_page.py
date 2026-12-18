"""The passphrase page the connector opens once, on first connect."""

LOGIN_PAGE = """<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>photos</title>
<style>
 :root{color-scheme:light dark}
 body{font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
      display:grid;place-items:center;min-height:100dvh;margin:0;
      background:#f5f6f4;color:#191d1c}
 @media(prefers-color-scheme:dark){body{background:#0f1211;color:#e6e9e6}
   form{background:#161a19!important;border-color:#262c2a!important}
   input{background:#0f1211!important;color:#e6e9e6!important;border-color:#262c2a!important}}
 form{background:#fff;border:1px solid #dce0dc;border-radius:6px;padding:28px;
      width:min(360px,90vw);display:grid;gap:14px}
 h1{margin:0;font-size:19px;font-weight:600}
 p{margin:0;color:#5d6764;font-size:14px}
 input{font:inherit;padding:10px 12px;border:1px solid #dce0dc;border-radius:4px;
       background:#fff;color:inherit}
 button{font:inherit;font-weight:600;padding:10px;border:0;border-radius:4px;
        background:#0f5f59;color:#fff;cursor:pointer}
 .err{color:#a5522b;font-size:14px}
</style>
<form method="post">
  <h1>photos</h1>
  <p>Connecting Claude to the family photos (Immich).</p>
  <input type="hidden" name="k" value="__KEY__">
  <input type="password" name="passphrase" placeholder="Passphrase" autofocus
         autocomplete="current-password">
  __ERROR__
  <button type="submit">Authorise</button>
</form>
"""


