import React from 'react';

const Analytics: React.FC = () => {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Analytics</h2>
        <p className="mt-1 text-sm text-gray-500">
          Document processing analytics and insights
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="bg-white shadow rounded-lg p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">
            Processing Volume
          </h3>
          <p className="text-gray-500">Chart will be displayed here...</p>
        </div>

        <div className="bg-white shadow rounded-lg p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">
            Accuracy Trends
          </h3>
          <p className="text-gray-500">Chart will be displayed here...</p>
        </div>

        <div className="bg-white shadow rounded-lg p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">
            Document Types
          </h3>
          <p className="text-gray-500">Chart will be displayed here...</p>
        </div>

        <div className="bg-white shadow rounded-lg p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">
            Processing Time
          </h3>
          <p className="text-gray-500">Chart will be displayed here...</p>
        </div>
      </div>
    </div>
  );
};

export default Analytics;
