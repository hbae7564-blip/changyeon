// 소스(css·data·core·app)를 한 개의 HTML 파일로 합친다.  →  dist/saju-app.html
//   node build.js
const fs = require('fs');
const path = require('path');
const read = (f) => fs.readFileSync(path.join(__dirname, 'src', f), 'utf8');

// </script> 가 코드 안에 들어 있으면 HTML 이 깨지므로 안전하게 바꿔 준다.
const safe = (code) => code.replace(/<\/script/gi, '<\\/script');

const html = read('index.template.html')
  .replace('/*__CSS__*/', () => read('style.css'))
  .replace('/*__DATA__*/', () => safe(read('data.js')))
  .replace('/*__CORE__*/', () => safe(read('saju-core.js')))
  .replace('/*__APP__*/', () => safe(read('app.js')));

if (/\/\*__[A-Z]+__\*\//.test(html)) throw new Error('치환되지 않은 자리표시자가 남아 있습니다');

fs.mkdirSync(path.join(__dirname, 'dist'), { recursive: true });
const out = path.join(__dirname, 'dist', 'saju-app.html');
fs.writeFileSync(out, html);
console.log('만들었습니다:', out, '(' + Math.round(Buffer.byteLength(html) / 1024) + ' KB)');
