import React from 'react';
import { motion } from 'framer-motion';

const ConnectionStatus = ({ connected }) => {
  return (
    <div className="flex items-center space-x-3">
      <motion.div
        animate={{ scale: connected ? 1 : 0.8, opacity: connected ? 1 : 0.5 }}
        className={`w-3 h-3 rounded-full ${connected ? 'bg-green-500' : 'bg-red-500'}`}
      />
      <span className={`text-sm ${connected ? 'text-green-300' : 'text-red-300'}`}>
        {connected ? 'Connected' : 'Disconnected'}
      </span>
    </div>
  );
};

export default ConnectionStatus;