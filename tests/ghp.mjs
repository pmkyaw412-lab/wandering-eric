import http from "node:http";import{readFileSync,existsSync,statSync}from"node:fs";import path from"node:path";
const [dir,port]=process.argv.slice(2),T={".html":"text/html; charset=utf-8",".js":"text/javascript",".json":"application/json",".svg":"image/svg+xml",".ico":"image/x-icon",".png":"image/png",".txt":"text/plain",".xml":"text/xml"};
const file=f=>existsSync(f)&&statSync(f).isFile();
http.createServer((q,r)=>{let p=new URL(q.url,"http://x").pathname,f=path.join(dir,p.endsWith("/")?p+"index.html":p),c=200;
 if(!file(f)){if(!p.endsWith("/")&&file(f+".html"))f+=".html";else{f=path.join(dir,"404.html");c=404}}
 r.writeHead(c,{"content-type":T[path.extname(f)]||"application/octet-stream"});r.end(readFileSync(f))}).listen(+port);
