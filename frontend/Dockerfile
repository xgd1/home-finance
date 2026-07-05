FROM nginx:alpine

# 将前端静态文件复制到 nginx html 根目录
COPY static/ /usr/share/nginx/html/
COPY templates/index.html /usr/share/nginx/html/index.html
COPY nginx.conf /etc/nginx/conf.d/default.conf
RUN chmod -R 755 /usr/share/nginx/html

EXPOSE 80