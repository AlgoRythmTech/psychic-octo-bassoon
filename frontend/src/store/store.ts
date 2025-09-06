import { configureStore } from '@reduxjs/toolkit';
import authSlice from './slices/authSlice';
import patientSlice from './slices/patientSlice';
import diagnosisSlice from './slices/diagnosisSlice';
import uiSlice from './slices/uiSlice';

export const store = configureStore({
  reducer: {
    auth: authSlice,
    patient: patientSlice,
    diagnosis: diagnosisSlice,
    ui: uiSlice,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: {
        ignoredActions: ['persist/PERSIST'],
      },
    }),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
