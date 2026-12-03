FROM node:24-alpine

WORKDIR /app
COPY frontend/tv-display/package*.json ./
RUN npm ci || npm install
COPY frontend/tv-display/ ./

EXPOSE 5174
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5174"]
