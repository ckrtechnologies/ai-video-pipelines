import { configureStore } from '@reduxjs/toolkit';
import authReducer from './authSlice.js';
import { baseApi } from './baseApi.js';

export const store = configureStore({
  reducer: {
    auth: authReducer,
    [baseApi.reducerPath]: baseApi.reducer,
  },
  middleware: (getDefault) => getDefault().concat(baseApi.middleware),
});
