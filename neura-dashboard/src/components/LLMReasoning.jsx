import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';

const LLMReasoning = ({ reasoningHistory, isVisible }) => {
  return (
    <AnimatePresence>
      {isVisible && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: 'auto', opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          className="bg-black/20 backdrop-blur-sm rounded-xl p-6 border border-blue-500/20"
        >
          <h3 className="text-xl font-bold text-white mb-4">🧠 LLM Reasoning Chain</h3>
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {reasoningHistory.map((entry) => (
              <motion.div
                key={entry.id}
                initial={{ x: -20, opacity: 0 }}
                animate={{ x: 0, opacity: 1 }}
                className="p-3 bg-slate-800/30 rounded-lg border border-slate-600/30"
              >
                <div className="flex items-center justify-between mb-2">
                  <span className="font-semibold text-blue-300">{entry.agent}</span>
                  <div className="flex items-center space-x-2 text-xs">
                    <span className="text-gray-400">{entry.timestamp}</span>
                    <span className="text-green-400">{(entry.confidence * 100).toFixed(1)}%</span>
                  </div>
                </div>
                <p className="text-sm text-gray-300">{entry.reasoning}</p>
              </motion.div>
            ))}
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

export default LLMReasoning;