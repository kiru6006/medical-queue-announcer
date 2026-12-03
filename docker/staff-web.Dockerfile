FROM node:24-alpine

WORKDIR /app
COPY frontend/staff-web/package*.json ./
RUN npm ci || npm install
COPY frontend/staff-web/ ./
COPY packages/api-client/ /packages/api-client/

EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
