"""Print the download URL of the newest Safari Technology Preview for this macOS."""
import platform, re, urllib.request
major = int(platform.mac_ver()[0].split('.')[0])
page = urllib.request.urlopen('https://developer.apple.com/safari/resources/', timeout=60).read().decode('utf-8', 'replace').replace('&nbsp;', ' ')
found = {int(v): u for u, v in re.findall(r'href="(https://[^"]+/SafariTechnologyPreview\.dmg)".*?for macOS\s+(\d+)', page, re.S)}
if major not in found:
    raise SystemExit(f'No Safari Technology Preview for macOS {major}; offered: {sorted(found)}')
print(found[major])
