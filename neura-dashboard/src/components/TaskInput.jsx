import React, { useState } from 'react';
import { motion } from 'framer-motion';

const TaskInput = ({ onTaskSubmit, isProcessing, currentTask }) => {
  const [instruction, setInstruction] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    if (instruction.trim() && !isProcessing) {
      onTaskSubmit(instruction.trim());
      setInstruction('');
    }
  };

  const sampleTasks = [
    "Move Robot-1 to Assembly Station and pick up blue box",
    "Navigate all available robots to charging stations",
    "Pick and place operation: Move red components to QC area",
    "Coordinate robots to clear Dock-A for incoming shipment",
    "Execute quality inspection on Station-3 products"
  ];

  return (
    <div className="bg-black/20 backdrop-blur-sm rounded-xl p-6 border border-blue-500/20">
      <h3 className="text-xl font-bold text-white mb-4">Task Control Center</h3>
      
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-blue-200 mb-2">
            Natural Language Instruction
          </label>
          <div className="flex space-x-3">
            <input
              type="text"
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="Enter task instruction (e.g., 'pick up the blue box')"
              className="flex-1 px-4 py-3 bg-slate-800/50 border border-slate-600/50 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/25"
              disabled={isProcessing}
            />
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              type="submit"
              disabled={!instruction.trim() || isProcessing}
              className="px-6 py-3 bg-gradient-to-r from-blue-600 to-purple-600 text-white font-semibold rounded-lg disabled:opacity-50 disabled:cursor-not-allowed hover:from-blue-700 hover:to-purple-700 transition-all"
            >
              {isProcessing ? '⚡ Processing...' : '🚀 Execute'}
            </motion.button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <span className="text-sm text-gray-400">Quick examples:</span>
          {sampleTasks.map((task, index) => (
            <button
              key={index}
              type="button"
              onClick={() => setInstruction(task)}
              disabled={isProcessing}
              className="px-3 py-1 bg-slate-700/50 text-blue-300 text-xs rounded-full hover:bg-slate-600/50 transition-colors disabled:opacity-50"
            >
              {task}
            </button>
          ))}
        </div>
      </form>

      {currentTask && (
        <div className="mt-4 p-4 bg-blue-500/10 border border-blue-500/30 rounded-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="font-semibold text-white">Current Task:</span>
            <span className={`px-2 py-1 rounded text-xs ${
              currentTask.status === 'processing' ? 'bg-yellow-500/20 text-yellow-300' :
              currentTask.status === 'completed' ? 'bg-green-500/20 text-green-300' :
              'bg-gray-500/20 text-gray-300'
            }`}>
              {currentTask.status}
            </span>
          </div>
          <p className="text-blue-200 text-sm mb-2">"{currentTask.instruction}"</p>
          <div className="w-full bg-gray-700 rounded-full h-2">
            <motion.div
              className="bg-blue-500 h-2 rounded-full"
              initial={{ width: 0 }}
              animate={{ width: `${currentTask.progress || 0}%` }}
              transition={{ duration: 0.5 }}
            />
          </div>
        </div>
      )}
    </div>
  );
};

export default TaskInput;