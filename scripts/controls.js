// Body of function (keys). Finds results of simple tests that would be true for the wrong reason.
const anyIdent = {}, owner = {};
const interfaces = Object.getOwnPropertyNames(self).filter((n) => /^[A-Z]/.test(n)).map((n) => self[n]).filter((I) => typeof I === 'function' && I.prototype);
for (const k of keys) {
  const p = k.split('.');
  if (p[0] === 'css' && p[1] === 'properties' && p.length > 3 && !(p[2] in anyIdent)) {
    // A property that also takes a made-up name says nothing about whether a certain name is supported.
    anyIdent[p[2]] = CSS.supports(p[2], 'bcd-control-ident');
  }
  if (p[0] === 'api' && p.length === 3 && p[1] !== p[2]) {
    // BCD lists members where they are defined. An object can also have the name from a subclass of the interface.
    const I = self[p[1]]; if (typeof I !== 'function' || !I.prototype || p[2] in I || p[2] in I.prototype) continue;
    const sub = interfaces.find((J) => I.prototype.isPrototypeOf(J.prototype) && Object.prototype.hasOwnProperty.call(J.prototype, p[2]));
    if (sub) owner[k] = sub.name;
  }
}
return {anyIdent: Object.keys(anyIdent).filter((p) => anyIdent[p]), owner};
