import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react';

export const baseApi = createApi({
  reducerPath: 'api',
  baseQuery: fetchBaseQuery({
    baseUrl: '/api',
    prepareHeaders: (headers, { getState }) => {
      const token = getState().auth.token;
      if (token) headers.set('authorization', `Bearer ${token}`);
      return headers;
    },
  }),
  tagTypes: ['Videos', 'Video', 'Channels', 'Pipelines'],
  endpoints: (builder) => ({
    login: builder.mutation({
      query: (body) => ({ url: '/auth/login', method: 'POST', body }),
    }),
    getPipelines: builder.query({
      query: () => '/pipelines',
      transformResponse: (r) => r.data || [],
      providesTags: ['Pipelines'],
    }),
    getChannels: builder.query({
      query: () => '/channels',
      transformResponse: (r) => r.data || [],
      providesTags: ['Channels'],
    }),
    createChannel: builder.mutation({
      query: (body) => ({ url: '/channels', method: 'POST', body }),
      invalidatesTags: ['Channels'],
    }),
    updateChannel: builder.mutation({
      query: ({ id, ...body }) => ({ url: `/channels/${id}`, method: 'PATCH', body }),
      invalidatesTags: ['Channels'],
    }),
    getVideos: builder.query({
      query: (params = {}) => ({ url: '/videos', params }),
      transformResponse: (r) => r.data || [],
      providesTags: ['Videos'],
    }),
    getVideo: builder.query({
      query: (id) => `/videos/${id}`,
      transformResponse: (r) => r.data,
      providesTags: (_res, _err, id) => [{ type: 'Video', id }],
    }),
    createVideo: builder.mutation({
      query: (body) => ({ url: '/videos', method: 'POST', body }),
      invalidatesTags: ['Videos'],
    }),
    updateVideo: builder.mutation({
      query: ({ id, ...body }) => ({ url: `/videos/${id}`, method: 'PATCH', body }),
      invalidatesTags: (_res, _err, { id }) => ['Videos', { type: 'Video', id }],
    }),
    deleteVideo: builder.mutation({
      query: (id) => ({ url: `/videos/${id}`, method: 'DELETE' }),
      invalidatesTags: ['Videos'],
    }),
    cleanupOrphans: builder.mutation({
      query: () => ({ url: '/videos/cleanup-orphans', method: 'POST' }),
    }),
    stopRunningQueue: builder.mutation({
      query: () => ({ url: '/videos/queue/stop', method: 'POST' }),
      invalidatesTags: ['Videos'],
    }),
    bulkVideos: builder.mutation({
      query: (body) => ({ url: '/videos/bulk', method: 'POST', body }),
      invalidatesTags: ['Videos'],
    }),
    planTopics: builder.mutation({
      query: (body) => ({ url: '/videos/plan-topics', method: 'POST', body }),
    }),
    planBatch: builder.mutation({
      query: (body) => ({ url: '/videos/plan-batch', method: 'POST', body }),
      invalidatesTags: ['Videos'],
    }),
    updateVideoBeats: builder.mutation({
      query: ({ id, beats_json }) => ({ url: `/videos/${id}/beats`, method: 'PATCH', body: { beats_json } }),
      invalidatesTags: (_res, _err, { id }) => ['Videos', { type: 'Video', id }],
    }),
    regenerateBeats: builder.mutation({
      query: ({ id, provider }) => ({ url: `/videos/${id}/regenerate-beats`, method: 'POST', body: { provider } }),
      invalidatesTags: (_res, _err, { id }) => ['Videos', { type: 'Video', id }],
    }),
    updateVideoSchedule: builder.mutation({
      query: ({ id, scheduled_post_at }) => ({ url: `/videos/${id}/schedule`, method: 'PATCH', body: { scheduled_post_at } }),
      invalidatesTags: (_res, _err, { id }) => ['Videos', { type: 'Video', id }],
    }),
    approveVideo: builder.mutation({
      query: (id) => ({ url: `/videos/${id}/approve`, method: 'POST' }),
      invalidatesTags: (_res, _err, id) => ['Videos', { type: 'Video', id }],
    }),
    renderVideoNow: builder.mutation({
      query: (id) => ({ url: `/videos/${id}/render-now`, method: 'POST' }),
      invalidatesTags: (_res, _err, id) => ['Videos', { type: 'Video', id }],
    }),
    uploadYouTube: builder.mutation({
      query: (id) => ({ url: `/videos/${id}/upload-youtube`, method: 'POST' }),
      invalidatesTags: (_res, _err, id) => ['Videos', { type: 'Video', id }],
    }),
    getYouTubeConnectUrl: builder.mutation({
      query: (channelId) => ({ url: `/channels/${channelId}/youtube/connect`, method: 'GET' }),
    }),
  }),
});

export const {
  useLoginMutation,
  useGetPipelinesQuery,
  useGetChannelsQuery,
  useCreateChannelMutation,
  useUpdateChannelMutation,
  useGetVideosQuery,
  useGetVideoQuery,
  useCreateVideoMutation,
  useUpdateVideoMutation,
  useDeleteVideoMutation,
  useCleanupOrphansMutation,
  useStopRunningQueueMutation,
  useBulkVideosMutation,
  usePlanTopicsMutation,
  usePlanBatchMutation,
  useUpdateVideoBeatsMutation,
  useUpdateVideoScheduleMutation,
  useRegenerateBeatsMutation,
  useApproveVideoMutation,
  useRenderVideoNowMutation,
  useUploadYouTubeMutation,
  useGetYouTubeConnectUrlMutation,
} = baseApi;
