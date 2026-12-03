// Print the cash payment (draft or approved Payment Entry) recorded with a Sales Order.
// DMSPaymentPrint.button(order) gives the button markup, or '' when the order has no cash payment.
// Clicks are handled here for every page, so a page only has to render the button.
(function(){
	if(window.DMSPaymentPrint)return;

	const API='/api/method/dms.api.sales.get_advance_payment_print_html';
	const ICON='<svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path fill-rule="evenodd" d="M5 4v3H4a2 2 0 00-2 2v3a2 2 0 002 2h1v2a1 1 0 001 1h8a1 1 0 001-1v-2h1a2 2 0 002-2V9a2 2 0 00-2-2h-1V4a2 2 0 00-2-2H7a2 2 0 00-2 2zm8 0H7v3h6V4zm0 8H7v4h6v-4z" clip-rule="evenodd"/></svg>';

	const style=document.createElement('style');
	style.textContent=`
.pe-print-btn{display:inline-flex;align-items:center;gap:5px;min-height:30px;padding:5px 12px;border-radius:980px;border:1px solid rgba(0,0,0,.08);background:rgba(255,255,255,.8);font:inherit;font-size:12px;font-weight:600;color:#1d1d1f;cursor:pointer;white-space:nowrap}
.pe-print-btn:hover{background:#fff}
.pe-print-btn:focus-visible{outline:none;box-shadow:0 0 0 4px rgba(0,113,227,.22)}
.pe-print-btn[disabled]{opacity:.6;cursor:progress}
.pe-print-btn svg{width:14px;height:14px}`;
	document.head.appendChild(style);

	function esc(s){const el=document.createElement('div');el.textContent=s??'';return el.innerHTML}

	function button(order){
		if(!order||!order.advance_payment_entry)return '';
		return `<button type="button" class="pe-print-btn" data-order="${esc(order.name)}" aria-label="Print cash payment for ${esc(order.name)}">${ICON}<span>Print Payment</span></button>`;
	}

	async function print(orderName,btn){
		// open the tab inside the click, or the browser blocks it as a pop-up
		const win=window.open('','_blank');
		if(!win){alert('Allow pop-ups for this site to print the payment.');return}
		win.document.write('<p style="font-family:sans-serif;padding:24px">Loading payment…</p>');
		if(btn)btn.disabled=true;
		try{
			const res=await fetch(`${API}?sales_order=${encodeURIComponent(orderName)}`,{headers:{Accept:'application/json'}});
			const data=await res.json().catch(()=>({}));
			if(!res.ok||!data.message)throw new Error(serverError(data)||'Could not load the payment print.');
			win.document.open();
			win.document.write(data.message.html);
			win.document.write('<style>.print-hide{display:none!important}</style>');
			win.document.close();
			win.document.title=data.message.payment_entry;
			// let images and fonts load before the print dialog
			let printed=false;
			const doPrint=()=>{if(printed||win.closed)return;printed=true;win.focus();win.print()};
			win.addEventListener('load',doPrint);
			setTimeout(doPrint,2000);
		}catch(e){
			win.close();
			alert(e.message);
		}finally{
			if(btn)btn.disabled=false;
		}
	}

	function serverError(data){
		try{
			const msgs=JSON.parse(data._server_messages||'[]').map(m=>JSON.parse(m).message);
			if(msgs.length){const el=document.createElement('div');el.innerHTML=msgs.join(' ');return el.textContent}
		}catch(_){}
		return data.exception||'';
	}

	document.addEventListener('click',e=>{
		const btn=e.target.closest('.pe-print-btn');
		if(!btn)return;
		e.preventDefault();
		e.stopPropagation();
		print(btn.dataset.order,btn);
	});

	window.DMSPaymentPrint={button,print};
})();
