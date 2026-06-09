import React from 'react';
import { motion } from 'framer-motion';

const MetricsDashboard = ({ metrics }) => {
  const metricCards = [
    { label: 'Tasks Completed', value: metrics.tasks_completed, icon: '✅', color: 'from-green-500 to-green-600' },
    { label: 'Success Rate', value: `${metrics.success_rate}%`, icon: '📈', color: 'from-blue-500 to-blue-600' },
    { label: 'Active Robots', value: metrics.active_robots, icon: '🤖', color: 'from-purple-500 to-purple-600' },
    { label: 'Avg Time (sec)', value: metrics.avg_completion_time, icon: '⏱️', color: 'from-orange-500 to-orange-600' }
  ];

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      {metricCards.map((metric, index) => (
        <motion.div
          key={metric.label}
          initial={{ y: 20, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          transition={{ delay: index * 0.1 }}
          className="bg-black/20 backdrop-blur-sm rounded-xl p-6 border border-blue-500/20"
        >
          <div className="flex items-center justify-between mb-2">
            <div className={`w-12 h-12 bg-gradient-to-r ${metric.color} rounded-lg flex items-center justify-center text-xl`}>
              {metric.icon}
            </div>
          </div>
          <div className="text-2xl font-bold text-white mb-1">{metric.value}</div>
          <div className="text-sm text-blue-200">{metric.label}</div>
        </motion.div>
      ))}
    </div>
  );
};

export default MetricsDashboard;