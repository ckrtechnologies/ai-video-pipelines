export class AppError extends Error {
  constructor(status, code, message, details = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function errorHandler(err, req, res, _next) {
  const status = err.status || 500;
  const code = err.code || (status === 500 ? 'INTERNAL_ERROR' : 'REQUEST_ERROR');
  const payload = {
    success: false,
    error: {
      code,
      message: err.message || 'Unexpected server error',
      ...(err.details ? { details: err.details } : {}),
    },
  };
  res.status(status).json(payload);
}
