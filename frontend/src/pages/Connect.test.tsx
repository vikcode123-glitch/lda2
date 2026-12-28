import {render,screen,cleanup} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {Provider} from 'react-redux';
import {afterEach,expect,it,vi} from 'vitest';
import {Connect} from './Connect';
import {store} from '../app/store';
afterEach(cleanup);
it('rejects external addresses before connecting',async()=>{
  const onConnected=vi.fn();
  render(<Provider store={store}><Connect onConnected={onConnected}/></Provider>);
  const user=userEvent.setup();
  const field=screen.getByLabelText('Backend address');
  await user.clear(field);await user.type(field,'https://example.com');
  await user.type(screen.getByLabelText('Access token'),'test-token');
  await user.click(screen.getByRole('button',{name:'Connect'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('local HTTP address');
  expect(onConnected).not.toHaveBeenCalled();
});
