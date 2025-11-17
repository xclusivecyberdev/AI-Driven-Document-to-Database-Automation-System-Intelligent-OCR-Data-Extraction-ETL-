import React from 'react';

const DocumentList: React.FC = () => {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Documents</h2>
        <p className="mt-1 text-sm text-gray-500">
          View and manage all processed documents
        </p>
      </div>

      <div className="bg-white shadow overflow-hidden sm:rounded-md">
        <div className="px-4 py-5 sm:p-6">
          <p className="text-gray-500">Document list will be displayed here...</p>
        </div>
      </div>
    </div>
  );
};

export default DocumentList;
