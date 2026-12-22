export default function AIAssistButton({ onClick, disabled=false, label='AI Assist' }) {
  return <button type='button' className='ai-btn ai-btn-secondary' onClick={onClick} disabled={disabled}>{label}</button>;
}
