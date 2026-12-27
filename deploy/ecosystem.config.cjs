module.exports = {
  apps: [
    {
      name: 'video-backend',
      cwd: './backend',
      script: 'src/server.js',
      interpreter: 'node',
      node_args: '--max-old-space-size=192',
      env: { NODE_ENV: 'production' },
    },
    {
      name: 'video-python-api',
      cwd: './python',
      script: '../faceless_pipeline/.venv/bin/uvicorn',
      args: 'app.main:app --host 127.0.0.1 --port 8001 --workers 1',
      interpreter: 'none',
      env: { PYTHONPATH: '.' },
    },
    {
      name: 'video-python-worker',
      cwd: './python',
      script: '../faceless_pipeline/.venv/bin/python',
      args: '-m app.worker',
      interpreter: 'none',
      env: { PYTHONPATH: '.' },
    },
  ],
};
