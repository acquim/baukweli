module.exports = function (api) {
  api.cache(true);
  return {
    presets: ['babel-preset-expo'],
    plugins: [
      [
        'module-resolver',
        {
          alias: {
            '@': './src',
            '@/components': './src/components',
            '@/services': './src/services',
            '@/store': './src/store',
            '@/constants': './src/constants',
            '@/utils': './src/utils',
            '@/types': './src/types',
          },
        },
      ],
      './babel-plugin-import-meta-env',
    ],
  };
};