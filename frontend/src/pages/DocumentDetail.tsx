import React from 'react';
import { useParams } from 'react-router-dom';

const DocumentDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Document Details</h2>
        <p className="mt-1 text-sm text-gray-500">
          Document ID: {id}
        </p>
      </div>

      <div className="bg-white shadow overflow-hidden sm:rounded-lg">
        <div className="px-4 py-5 sm:p-6">
          <p className="text-gray-500">Document details will be displayed here...</p>
        </div>
      </div>
    </div>
  );
};

export default DocumentDetail;
