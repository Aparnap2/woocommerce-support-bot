const path = require('path');

module.exports = {
  entry: './src/chatbot-client/index.tsx',
  output: {
    path: path.resolve(__dirname, 'wordpress-plugin/assets/js'),
    filename: 'chatbot-bundle.js',
    library: 'SupportBotChatbot',
    libraryTarget: 'umd'
  },
  resolve: {
    extensions: ['.tsx', '.ts', '.js', '.jsx']
  },
  module: {
    rules: [
      {
        test: /\.tsx?$/,
        use: 'ts-loader',
        exclude: /node_modules/
      },
      {
        test: /\.css$/,
        use: ['style-loader', 'css-loader']
      }
    ]
  },
  externals: {
    react: 'React',
    'react-dom': 'ReactDOM'
  },
  mode: process.env.NODE_ENV === 'production' ? 'production' : 'development'
};