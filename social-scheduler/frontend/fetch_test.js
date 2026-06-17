const http = require('http');

const options = {
  hostname: 'localhost',
  port: 8000,
  path: '/clients',
  method: 'GET',
  headers: {
    'X-API-Key': 'poc-key-2024'
  }
};

const req = http.request(options, (res) => {
  let data = '';
  res.on('data', (chunk) => { data += chunk; });
  res.on('end', () => {
    console.log(data);
  });
});

req.on('error', (e) => {
  console.error(`problem with request: ${e.message}`);
});

req.end();
