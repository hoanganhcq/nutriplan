import { useState } from 'react';

export default function useRequest() {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  async function run(operation, success) {
    setError('');
    setNotice('');
    setBusy(true);
    try {
      const result = await operation();
      if (success) setNotice(success);
      return result;
    }
    catch (problem) { setError(problem.message); }
    finally { setBusy(false); }
  }
  return { busy, error, notice, setError, setNotice, run };
}
